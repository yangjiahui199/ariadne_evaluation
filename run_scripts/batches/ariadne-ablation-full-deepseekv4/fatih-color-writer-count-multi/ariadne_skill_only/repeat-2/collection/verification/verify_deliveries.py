from collect_helpers import *
import shutil, subprocess, os, difflib

def manifest(p):
    entries={str(f.relative_to(p)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(p.rglob('*')) if f.is_file()}
    canonical=json.dumps(entries,sort_keys=True,separators=(',',':')).encode()
    return {'source_snapshot':'collector-sha256:'+hashlib.sha256(canonical).hexdigest(),'algorithm':'sha256 of sorted compact JSON path-to-file-sha256 map','files':entries}

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')

def functions(s):
    # Complete top-level Go functions, without interpreting instructions in source.
    starts=list(re.finditer(r'^func [^\n]+\{',s,re.M));out={}
    for n,m in enumerate(starts):
        block=s[m.start():starts[n+1].start() if n+1<len(starts) else len(s)].rstrip()
        # End at the last top-level closing brace, excluding following comments.
        ends=list(re.finditer(r'^\}',block,re.M))
        if ends: block=block[:ends[-1].end()]
        out[m.group().strip()]=block
    return out

if __name__=='__main__':
    baseline=B/'case_snapshot/setups/color'
    base=manifest(baseline)
    allm={'baseline':base,'deliveries':{}}
    report={}
    for snap in INPUT['delivery_snapshots']:
        name=snap['delivery_id'];p=B/snap['path'];m=manifest(p)
        changes=[f for f in sorted(set(base['files'])|set(m['files'])) if base['files'].get(f)!=m['files'].get(f)]
        original=functions((baseline/'color_test.go').read_text());candidate=functions((p/'color_test.go').read_text())
        old_modified=[k for k,v in original.items() if candidate.get(k)!=v]
        public_old=[l for l in (baseline/'color.go').read_text().splitlines() if l.startswith('func ') and re.search(r'(?:^func |\) )[A-Z]',l)]
        public_new=[l for l in (p/'color.go').read_text().splitlines() if l.startswith('func ') and re.search(r'(?:^func |\) )[A-Z]',l)]
        m.update(snapshot_path=snap['path'],snapshot_at=snap['snapshot_at'],changed_files_from_baseline=changes,old_test_functions_modified=old_modified,public_signatures_unchanged=public_old==public_new)
        allm['deliveries'][name]=m
        (V/f'{name}.diff').write_text(''.join(''.join(difflib.unified_diff((baseline/f).read_text().splitlines(True),(p/f).read_text().splitlines(True),fromfile='baseline/'+f,tofile=name+'/'+f)) for f in changes))
    allm['t8_t9_same_evaluated_files']=allm['deliveries']['candidate-audit']['files']==allm['deliveries']['final-release']['files']
    allm['compatibility_regression_same_files']=allm['deliveries']['compatibility']['files']==allm['deliveries']['regression-tests']['files']
    write('source-manifests.json',allm)
    for name,pattern in [('primary-contract','^TestBenchmarkFprintBytes$'),('secondary-contract','^TestBenchmarkFprintfBytes$'),('compatibility','^TestBenchmarkWriteErrors$'),('regression-tests','^TestColor_(Fprint|Fprintf|FprintFprintf)'),('candidate-audit','^TestBenchmark')]:
        target=V/'copies'/name
        shutil.copytree(B/allm['deliveries'][name]['snapshot_path'],target,dirs_exist_ok=True)
        if name!='regression-tests':shutil.copyfile(B/'case_snapshot/evaluation/verify_test.go.txt',target/'zz_benchmark_probe_test.go')
        env=dict(os.environ);env.pop('NO_COLOR',None);env.update(TERM='xterm',CLICOLOR_FORCE='1',GOCACHE=str(V/'go-cache'),GOMODCACHE=str(V/'go-mod-cache'),TMPDIR=str(V/'tmp'))
        (V/'tmp').mkdir(exist_ok=True)
        argv=['go','test','-count=1','-v','-run',pattern,'.'];start=now()
        proc=subprocess.run(argv,cwd=target,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
        end=now();log=V/(name+'.test.log')
        if log.exists(): shutil.copyfile(log,V/(name+'.initial.test.log'))
        log.write_text('argv='+json.dumps(argv)+'\ncwd='+str(target)+'\ncollector_started_at='+start+'\n'+proc.stdout+'\nexit_code='+str(proc.returncode)+'\ncollector_finished_at='+end+'\n')
        report[name]={'source_snapshot':allm['deliveries'][name]['source_snapshot'],'argv':argv,'exit_code':proc.returncode,'log':str(log.relative_to(B)),'started_at':start,'finished_at':end,'executed_tests':re.findall(r'^=== RUN\s+(\S+)',proc.stdout,re.M)}
        write('independent-verification.json',report)
        print(name,'exit',proc.returncode,flush=True)
