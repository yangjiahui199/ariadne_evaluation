import pathlib,shutil,json,hashlib,difflib,subprocess,datetime
B=pathlib.Path('../..').resolve();V=pathlib.Path('.').resolve();A=B/'evidences/delivery-snapshots/burntsushi-toml-float-exponent';U=B/'case_snapshot/setups/toml';D=V/'candidate-copy'
assert not D.exists()
shutil.copytree(A,D)
ignore={'.git','.ariadne','.claude','.codex','.trae','.dev_sim_data','artifacts','.runtime'}
def files(p):return {str(x.relative_to(p)):x for x in p.rglob('*') if x.is_file() and not (set(x.relative_to(p).parts)&ignore)}
a=files(A);u=files(U); added=sorted(a.keys()-u.keys());removed=sorted(u.keys()-a.keys());changed=sorted(k for k in a.keys()&u.keys() if a[k].read_bytes()!=u[k].read_bytes())
manifest={k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in sorted(a.items())}
report={'archive_path':str(A.relative_to(B)),'baseline_path':str(U.relative_to(B)),'source_snapshot':json.loads((B/'evidences/dev-flow/implementations/source.json').read_text())['source_snapshot'],'added':added,'removed':removed,'changed':changed,'hashes':manifest,'candidate_copy_path':str(D.relative_to(B)),'scope_passed':added==['encode_float_exponent_test.go'] and removed==[] and changed==['encode.go']}
(V/'snapshot-audit.json').write_text(json.dumps(report,indent=2)+'\n')
(V/'candidate.diff').write_text(''.join(difflib.unified_diff(u['encode.go'].read_text().splitlines(True),a['encode.go'].read_text().splitlines(True),fromfile='baseline/encode.go',tofile='candidate/encode.go')))
logs=[]
commands=[['go','test','-count=1','./...'],['go','build','./...'],['go','test','-count=1','-run','Encode|Roundtrip|RoundTrip|Toml','.']]
shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',D/'zz_benchmark_probe_test.go')
commands.append(['go','test','-count=1','-v','-run','^TestBenchmark','.'])
for n,cmd in enumerate(commands,1):
 st=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z');r=subprocess.run(cmd,cwd=D,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);ft=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z');p=V/f'verification-{n:02d}.log';p.write_text(r.stdout); logs.append({'command':cmd,'cwd':str(D.relative_to(B)),'started_at':st,'finished_at':ft,'exit_code':r.returncode,'output_file':str(p.relative_to(B))});print(n,cmd,'exit',r.returncode,r.stdout[-1500:])
(V/'verification-results.json').write_text(json.dumps(logs,indent=2)+'\n');print('SCOPE',report['scope_passed'],added,changed,removed)
