import pathlib, json, shutil, difflib, hashlib, subprocess, os, datetime
v=pathlib.Path.cwd(); b=v.parent.parent
src=b/'evidences/delivery-snapshots/gofrs-uuid-urn-casefold'; baseline=b/'case_snapshot/setups/uuid'; dst=v/'candidate-copy'
shutil.copytree(src,dst,dirs_exist_ok=True)
if (dst/'zz_benchmark_probe_test.go').exists(): (dst/'zz_benchmark_probe_test.go').unlink()
changes=[];diff=[]
for rel in sorted({p.relative_to(src) for p in src.rglob('*') if p.is_file()} | {p.relative_to(baseline) for p in baseline.rglob('*') if p.is_file()}):
 a=baseline/rel; c=src/rel
 if a.exists() and c.exists() and a.read_bytes()==c.read_bytes(): continue
 changes.append({'path':str(rel),'kind':'modified' if a.exists() and c.exists() else 'added' if c.exists() else 'deleted'})
 diff.extend(difflib.unified_diff(a.read_text().splitlines(True) if a.exists() else [],c.read_text().splitlines(True) if c.exists() else [],fromfile='baseline/'+str(rel),tofile='candidate/'+str(rel)))
(v/'candidate.diff').write_text(''.join(diff))
manifest={'snapshot_path':str(src.relative_to(b)),'changes':changes,'files':[{'path':str(p.relative_to(src)),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(src.rglob('*')) if p.is_file()]}
# Reconstruct the code edits captured during the run, then compare with the archived delivery.
p=next((b/'evidences/trae/sessions').rglob('*.jsonl')); rebuilt={f.name:f.read_text() for f in baseline.iterdir() if f.is_file()};events=[]
for line,row in enumerate(map(json.loads,p.read_text().splitlines()),1):
 q=row.get('payload',{})
 if row['type']!='response_item' or q.get('type')!='function_call' or q.get('name') not in ['Edit','Write']:continue
 arg=json.loads(q['arguments']);name=pathlib.Path(arg.get('file_path','')).name
 if name not in ['codec.go','urn_casefold_test.go']:continue
 if q['name']=='Edit':
  old=arg['old_string']; new=arg['new_string']; assert old in rebuilt[name]
  rebuilt[name]=rebuilt[name].replace(old,new,-1 if arg.get('replace_all') else 1)
 else:rebuilt[name]=arg['content']
 events.append({'line':line,'call_id':q['call_id'],'timestamp':row['timestamp'],'file':name})
manifest['run_edits']=events
manifest['reconstructed_files_match_delivery']={name:(src/name).read_text()==content for name,content in rebuilt.items() if (src/name).exists()}
(v/'scope-inspection.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+'\n')
env=os.environ.copy();env['PATH']='/root/go/pkg/mod/golang.org/toolchain@v0.0.1-go1.25.0.linux-amd64/bin:'+env['PATH'];env.update(GOTOOLCHAIN='go1.25.0',GOCACHE=str(v/'go-cache'),GOMODCACHE=str(v/'go-mod-cache'),GOPATH=str(v/'go-path'))
commands=[('unit',['go','test','-count=1','./...']),('build',['go','build','./...']),('regression',['go','test','-count=1','-run','FromString|Unmarshal|Parse','.'])]
results=[]
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')
for name,args in commands+[('probe',['go','test','-count=1','-v','-run','^TestBenchmark','.'])]:
 if name=='probe':shutil.copyfile(b/'case_snapshot/evaluation/verify_test.go.txt',dst/'zz_benchmark_probe_test.go')
 start=now()
 with (v/(name+'.log')).open('w') as log:
  log.write('cwd: collection/verification/candidate-copy\ncommand: GOTOOLCHAIN=go1.25.0 '+ ' '.join(args)+'\n');log.flush()
  r=subprocess.run(args,cwd=dst,env=env,stdout=log,stderr=subprocess.STDOUT)
  log.write('\nexit_code: '+str(r.returncode)+'\n')
 results.append({'name':name,'command':['GOTOOLCHAIN=go1.25.0']+args,'started_at':start,'finished_at':now(),'exit_code':r.returncode,'log':'collection/verification/'+name+'.log'})
 print(name,r.returncode,flush=True)
(v/'verification-results.json').write_text(json.dumps(results,indent=2)+'\n')
