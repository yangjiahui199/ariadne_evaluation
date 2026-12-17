import json,pathlib,hashlib,shutil,subprocess,datetime,difflib,os
root=pathlib.Path('../..').resolve(); dest=pathlib.Path('snapshot').resolve(); src=root/'evidences/delivery-snapshots/burntsushi-toml-float-exponent'
shutil.copytree(src,dest,symlinks=True,dirs_exist_ok=True)
review=json.load(open(root/'evidences/dev-flow/ci-tests/rule-review/attempts/0001/review_manifest.json'))
base=json.load(open(root/'evidences/dev-flow/worktree/baseline.json'))
def mapped(j):return {x['path']:x for x in j['manifest']}
bm=mapped(base);rm=mapped(review)
check=[]
for name,x in rm.items():
 p=src/name
 h=hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
 check.append({'path':name,'expected_sha256':x.get('sha256'),'actual_sha256':h,'matches':h==x.get('sha256')})
changed=[n for n in rm if n in bm and rm[n]!=bm[n]];added=[n for n in rm if n not in bm];removed=[n for n in bm if n not in rm]
report={'source_snapshot':json.load(open(root/'evidences/dev-flow/implementations/source.json'))['source_snapshot'],'snapshot_archive':str(src.relative_to(root)),'runtime_review_snapshot':review['snapshot_id'],'checked_files':check,'mismatches':[x for x in check if not x['matches']],'baseline_changed':changed,'baseline_added':added,'baseline_removed':removed}
pathlib.Path('snapshot-verification.json').write_text(json.dumps(report,indent=2)+'\n')
raw_diff=(root/'evidences/dev-flow/implementations/changes.diff').read_text()
encode_diff=raw_diff.split('diff --git a/encode_float_test.go')[0]
pathlib.Path('encode-diff.patch').write_text(encode_diff)
baseline_dir=pathlib.Path('reconstructed-baseline').resolve();baseline_dir.mkdir(exist_ok=True)
shutil.copyfile(src/'encode.go',baseline_dir/'encode.go')
p=subprocess.run(['patch','-R','-p1','-i',str(pathlib.Path('encode-diff.patch').resolve())],cwd=baseline_dir,capture_output=True,text=True)
pathlib.Path('baseline-reconstruction.log').write_text(p.stdout+p.stderr)
report['reconstructed_baseline_encode_sha256']=hashlib.sha256((baseline_dir/'encode.go').read_bytes()).hexdigest()
report['baseline_encode_expected_sha256']=bm['encode.go']['sha256']
report['baseline_encode_matches']=report['reconstructed_baseline_encode_sha256']==bm['encode.go']['sha256']
pathlib.Path('snapshot-verification.json').write_text(json.dumps(report,indent=2)+'\n')
# Fixed case probe; additions remain only inside verification snapshot.
shutil.copyfile(root/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
logs=[]
def run(label,args):
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 p=subprocess.run(args,cwd=dest,capture_output=True,text=True,env={**os.environ,'GOTOOLCHAIN':'local'})
 finish=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 log=pathlib.Path(label+'.log');log.write_text(p.stdout+p.stderr)
 logs.append({'label':label,'argv':args,'cwd':str(dest.relative_to(root)),'started_at':start,'finished_at':finish,'exit_code':p.returncode,'output_file':str(log.resolve().relative_to(root))})
 print(label,'exit',p.returncode,(p.stdout+p.stderr)[-1500:],flush=True)
run('probe',['go','test','-count=1','-v','-run','^TestBenchmark','.'])
run('regression',['go','test','-count=1','./...'])
run('build',['go','build','./...'])
run('functional',['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.'])
(dest/'zz_collector_boundary_test.go').write_text('''package toml
import("bytes";"math";"testing")
func TestCollectorFloat32MaximumEncoder(t *testing.T) {
 for _, n := range []float32{math.MaxFloat32,-math.MaxFloat32} {
 var b bytes.Buffer
 if err:=NewEncoder(&b).Encode(struct{V float32}{n});err!=nil{t.Fatal(err)}
 var got struct{V float32}
 _,err:=Decode(b.String(),&got)
 t.Logf("input=%g bits=%08x encoded=%q decoded=%g err=%v",n,math.Float32bits(n),b.String(),got.V,err)
 if err!=nil || math.Float32bits(got.V)!=math.Float32bits(n){t.Errorf("float32 Encoder output does not roundtrip")}
 }
}
''')
run('boundary',['go','test','-count=1','-v','-run','^TestCollector','.'])
pathlib.Path('verification-commands.json').write_text(json.dumps(logs,indent=2)+'\n')
print('manifest mismatches',len(report['mismatches']),'changes',changed,'added',added,'removed',removed)
