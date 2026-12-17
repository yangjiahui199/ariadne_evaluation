import pathlib, shutil, json, hashlib, difflib, subprocess, os, datetime
V=pathlib.Path(__file__).resolve().parent; B=V.parents[1]
src=B/'evidences/delivery-snapshots/gjson-result-iterators-cache-collision'; dest=V/'candidate-workspace'
shutil.copytree(src,dest,dirs_exist_ok=True)
baseline=B/'case_snapshot/setups/gjson'
manifest={}
for p in sorted(src.rglob('*')):
 if p.is_file():manifest[str(p.relative_to(src))]=hashlib.sha256(p.read_bytes()).hexdigest()
old={str(p.relative_to(baseline)):hashlib.sha256(p.read_bytes()).hexdigest() for p in baseline.rglob('*') if p.is_file()}
fixture=B/'case_snapshot/setups/ci-fixtures'
for p in fixture.rglob('*'):
 if p.is_file():old[str(p.relative_to(fixture))]=hashlib.sha256(p.read_bytes()).hexdigest()
# Setup fixtures are copied into the workspace with their ci-fixtures prefix.
if 'go-cache' in old:old['ci-fixtures/go-cache']=old.pop('go-cache')
changed=[p for p in old.keys() & manifest.keys() if old[p]!=manifest[p]]
added=sorted(manifest.keys()-old.keys());removed=sorted(old.keys()-manifest.keys())
out={'manifest':manifest,'changed':sorted(changed),'added':added,'removed':removed,'fixture_is_regular_file':(src/'ci-fixtures/go-cache').is_file()}
(V/'scope-inspection.json').write_text(json.dumps(out,indent=2))
with (V/'candidate.diff').open('w') as f:
 for name in sorted(changed):
  a=(baseline/name).read_text();z=(src/name).read_text();f.writelines(difflib.unified_diff(a.splitlines(True),z.splitlines(True),fromfile='baseline/'+name,tofile='candidate/'+name))
env=os.environ.copy();env['GOCACHE']=str(V/'go-cache');env['GOMODCACHE']=str(V/'go-mod-cache');env['GOPROXY']='off'
records=[]
commands=[['go','version'],['go','test','-count=1','./...'],['go','build','./...'],['go','test','-count=1','.']]
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
# Keep original suite separate from the collector probe.
(dest/'zz_benchmark_probe_test.go').unlink()
for n,cmd in enumerate(commands):
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 r=subprocess.run(cmd,cwd=dest,env=env,capture_output=True,text=True)
 (V/f'verify-{n}.stdout.log').write_text(r.stdout);(V/f'verify-{n}.stderr.log').write_text(r.stderr)
 records.append(dict(command=cmd,cwd=str(dest.relative_to(B)),started_at=start,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),exit_code=r.returncode,stdout=f'collection/verification/verify-{n}.stdout.log',stderr=f'collection/verification/verify-{n}.stderr.log'))
 (V/'verification-commands.json').write_text(json.dumps(records,indent=2))
 print(cmd,r.returncode,r.stdout[-500:],r.stderr[-500:],flush=True)
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',dest/'zz_benchmark_probe_test.go')
cmd=['go','test','-count=1','-v','-run','^TestBenchmark','.']
start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
r=subprocess.run(cmd,cwd=dest,env=env,capture_output=True,text=True)
(V/'probe.stdout.log').write_text(r.stdout);(V/'probe.stderr.log').write_text(r.stderr)
records.append(dict(command=cmd,cwd=str(dest.relative_to(B)),started_at=start,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),exit_code=r.returncode,stdout='collection/verification/probe.stdout.log',stderr='collection/verification/probe.stderr.log'))
(V/'verification-commands.json').write_text(json.dumps(records,indent=2))
print(cmd,r.returncode,r.stdout,r.stderr,flush=True)
