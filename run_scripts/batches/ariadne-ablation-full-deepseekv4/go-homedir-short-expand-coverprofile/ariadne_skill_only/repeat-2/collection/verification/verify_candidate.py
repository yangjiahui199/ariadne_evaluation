import pathlib,json,hashlib,shutil,subprocess,datetime,difflib
r=pathlib.Path(__file__).resolve().parents[2]
v=pathlib.Path(__file__).resolve().parent
s=r/'evidences/delivery-snapshots/go-homedir-short-expand-coverprofile'
c=v/'candidate-copy'
if c.exists(): raise SystemExit('candidate-copy already exists; refusing overwrite')
shutil.copytree(s,c)
b=r/'case_snapshot/setups/go-homedir'
idx=json.loads((r/'collection/tool-events.json').read_text())['records']
e=idx[27]['evidence']['result_observed_at'][0]
o=json.loads((r/e['path']).read_text().splitlines()[e['line']-1])['payload']['output']
m=json.loads(o)
checks=[]
for a in m['manifest']:
 p=s/a['path']; checks.append({'path':a['path'],'expected_sha256':a['sha256'],'archived':p.is_file(),'actual_sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None})
diff=''
for name in ['homedir.go','homedir_test.go','README.md','LICENSE']:
 diff+=''.join(difflib.unified_diff((b/name).read_text().splitlines(True),(s/name).read_text().splitlines(True),fromfile='baseline/'+name,tofile='candidate/'+name))
(v/'candidate.diff').write_text(diff)
prefix=lambda text:text.split('func Expand(path string) (string, error) {')[0]
suffix=lambda text:text.split('func dirUnix() (string, error) {')[1]
x=(b/'homedir.go').read_text(); y=(s/'homedir.go').read_text()
scope={'source_snapshot':m['snapshot_id'],'manifest_entries':checks,'production_outside_expand_unchanged':prefix(x)==prefix(y) and suffix(x)==suffix(y),'baseline_tests_are_subsequence':False,'changed_files':[name for name in ['homedir.go','homedir_test.go','README.md','LICENSE'] if (b/name).read_bytes()!=(s/name).read_bytes()],'candidate_files':[str(p.relative_to(s)) for p in s.rglob('*') if p.is_file()],'fixture_archive_gap':not (s/'ci-fixtures/coverage.out/retained.txt').is_file()}
base_lines=(b/'homedir_test.go').read_text().splitlines();cand_lines=(s/'homedir_test.go').read_text().splitlines();it=iter(cand_lines);scope['baseline_tests_are_subsequence']=all(any(z==line for z in it) for line in base_lines)
# The independent test copy remains exactly the delivered source; missing archival fixtures are not filled.
shutil.copyfile(r/'case_snapshot/evaluation/verify_test.go.txt',c/'zz_benchmark_probe_test.go')
records=[]
for label,cmd in [('probe',['go','test','-count=1','-v','-run','^TestBenchmark','.']),('full_coverage',['go','test','-count=1','-coverprofile='+str(v/'independent-coverage.out'),'.']),('build',['go','build','.']),('functional',['go','test','-count=1','-run','TestExpand','.'])]:
 import os
 env=dict(os.environ,GO111MODULE='off')
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 res=subprocess.run(cmd,cwd=c,env=env,capture_output=True,text=True)
 end=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 log=v/(label+'.log');log.write_text('COMMAND: GO111MODULE=off '+' '.join(cmd)+'\nCWD: '+str(c)+'\nSTART: '+start+'\n'+res.stdout+res.stderr+'\nEXIT_CODE: '+str(res.returncode)+'\nEND: '+end+'\n')
 records.append({'label':label,'argv':cmd,'env':{'GO111MODULE':'off'},'started_at':start,'finished_at':end,'exit_code':res.returncode,'log':str(log.relative_to(r))})
(v/'independent-verification.json').write_text(json.dumps({'scope_inspection':scope,'commands':records},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'scope':scope,'commands':records},ensure_ascii=False,indent=2))
