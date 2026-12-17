import pathlib,shutil,json,subprocess,datetime,os,select,hashlib
V=pathlib.Path(__file__).resolve().parent
R=V.parent.parent
C=V/'candidate-copy';B=V/'baseline-copy'
for src,dst in [(R/'evidences/delivery-snapshots/jp-jsonl',C),(R/'case_snapshot/setups/jp',B)]:
 shutil.copytree(src,dst,dirs_exist_ok=True)
env=dict(os.environ);env.pop('JP_UNQUOTED',None);env['TMPDIR']=str(V/'tmp');pathlib.Path(env['TMPDIR']).mkdir(exist_ok=True)
results=[]
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
def execute(tag,args,cwd=C,input=None,env_extra=None):
 start=stamp();p=subprocess.run(args,cwd=cwd,input=input,capture_output=True,env=env| (env_extra or {}),timeout=60)
 (V/(tag+'.stdout.log')).write_bytes(p.stdout);(V/(tag+'.stderr.log')).write_bytes(p.stderr)
 d={'id':tag,'command':args,'cwd':str(cwd.relative_to(R)),'started_at':start,'finished_at':stamp(),'exit_code':p.returncode,'stdout_path':'collection/verification/'+tag+'.stdout.log','stderr_path':'collection/verification/'+tag+'.stderr.log'}
 results.append(d);return p
execute('candidate-build',['make','build']);execute('candidate-unit',['go','test','./...','-coverprofile='+str(V/'candidate.coverage.out'),'-cover','-count=1']);execute('candidate-make-test',['make','test']);execute('baseline-build',['make','build'],B)
checks=[]
def check(tag,args,data,out,code=0,err_parts=(),extra=None):
 p=execute(tag,['./jp']+args,input=data,env_extra=extra)
 ok=p.returncode==code and (out is None or p.stdout==out) and all(x.encode() in p.stderr for x in err_parts)
 checks.append({'id':tag,'passed':ok,'expected_code':code,'actual_code':p.returncode,'expected_stdout':None if out is None else out.decode()[:200],'actual_stdout':p.stdout.decode(errors='replace')[:200],'expected_stderr_contains':list(err_parts),'actual_stderr':p.stderr.decode(errors='replace')[:400]})
check('framing-basic',['--jsonl','@'],b'1\n2\r\n  \n\t\n3',b'1\n2\n3\n')
for i,data in enumerate([b'{}{}\n',b'{} xyz\n',b'true false\n']):check('framing-trailing-'+str(i),['--jsonl','@'],data,b'',2,('line 1','parse error'))
(V/'input.jsonl').write_bytes(b'{"a":1}\r\n{"a":2}')
(V/'expression.txt').write_text('a')
for flag in ['-f','--filename']:check('filename-'+flag.lstrip('-'),['--jsonl',flag,str(V/'input.jsonl'),'a'],b'',b'1\n2\n')
for flag in ['-e','--expr-file']:check('expr-'+flag.lstrip('-'),['--jsonl',flag,str(V/'expression.txt')],b'{"a":1}\n',b'1\n')
check('compact-null',['--jsonl','-c','missing'],b'{}\n{}\n',b'null\nnull\n')
check('compact-objects',['--jsonl','@'],b'{"a": [1, 2]}\n',b'{"a":[1,2]}\n')
for flag in ['--ast','-u','--unquoted']:check('conflict-'+flag.lstrip('-'),['--jsonl',flag,'@'],b'{}\n',b'',1)
check('env-conflict',['--jsonl','@'],b'{}\n',b'',1,extra={'JP_UNQUOTED':'true'})
check('env-disabled',['--jsonl','@'],b'{}\n',b'{}\n',extra={'JP_UNQUOTED':'false'})
for policy,out in [('stop',b'"Ada"\n'),('skip',b'"Ada"\n"Lin"\n')]:
 check('bad-json-'+policy,['--jsonl','--on-error='+policy,'name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',out,2,('line 2','parse error'))
 check('evaluation-'+policy,['--jsonl','--on-error='+policy,'sort(@)'],b'[2,1]\n42\n[4,3]\n',b'[1,2]\n'+(b'[3,4]\n' if policy=='skip' else b''),2,('line 2','evaluation error'))
check('byte-basic',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'12\r\n345\r\n6',b'12\n6\n',2,('line 2','too long'))
check('byte-raw-utf8',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),b'',2,('too long',))
check('byte-blank-overlong',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'   \n1\n',b'1\n',2,('line 1','too long'))
check('byte-bounded-recovery',['--jsonl','--on-error=skip','--max-record-bytes=10','@'],b'x'*2000000+b'\n1\n',b'1\n',2,('line 1','too long'))
N=10485776
check('byte-default-N',['--jsonl','@'],b'0'+b' '*(N-1)+b'\n',b'0\n')
check('byte-default-Nplus1',['--jsonl','@'],b'0'+b' '*N+b'\n',b'',2,('too long',))
check('byte-crlf-buffer-boundary',['--jsonl','--max-record-bytes=65535','@'],b'0'+b' '*65534+b'\r\n',b'0\n')
check('byte-overlong-exact-buffer-EOF',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b' '*65536,b'',2,('line 1','too long'))
for x in ['0','67108865','-1','abc','1.5','']:
 check('invalid-limit-'+(x or 'empty'),['--jsonl','--max-record-bytes='+x,'@'],b'',b'',1)
check('min-limit',['--jsonl','--max-record-bytes=1','@'],b'0\n',b'0\n')
check('max-limit',['--jsonl','--max-record-bytes=67108864','@'],b'0\n',b'0\n')
check('empty-input',['--jsonl','@'],b'',b'')
check('invalid-policy',['--jsonl','--on-error=other','@'],b'',b'',1)
check('missing-expression',['--jsonl'],b'',b'',1)
check('bad-expression',['--jsonl','--on-error=skip','a['],b'',b'',1)
check('missing-expr-file',['--jsonl','--on-error=skip','-e',str(V/'missing-expression')],b'',b'',1)
check('missing-input-file',['--jsonl','--on-error=skip','-f',str(V/'missing-input'),'@'],b'',b'',1)
for flag in ['--on-error=stop','--max-record-bytes=10485776']:check('legacy-reject-'+flag[2:].split('=')[0],[flag,'@'],b'{}',b'',1)
check('unknown-option',['--jsonl','--not-a-real-option','@'],b'{}',None,1)
check('serialization-failure',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n[1,2]\n',b'',3,('marshalling',))
# Keep stdin open to verify first output precedes EOF.
p=subprocess.Popen(['./jp','--jsonl','a'],cwd=C,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
p.stdin.write(b'{"a":7}\n');p.stdin.flush();ready=select.select([p.stdout],[],[],3)[0];first=p.stdout.readline() if ready else b'';p.stdin.close();rest=p.stdout.read();stderr=p.stderr.read();p.wait(timeout=5)
checks.append({'id':'output-before-EOF','passed':first==b'7\n' and p.returncode==0,'actual_first_output':first.decode(),'stdin_open_when_output_observed':bool(ready),'actual_code':p.returncode})
# Compare old CLI behavior with the archived original.
for i,(args,data) in enumerate([(['@'],b'{"a":[1,2]}'),(['-c','@'],b'{"a":[1,2]}'),(['-u','a'],b'{"a":"x"}'),(['--ast','a'],b''),(['sort(@)'],b'[3,1,2]'),(['missing'],b'{}'),(['a['],b'{}'),(['@'],b'{bad'),(['@'],b'{}{}'),([],b'{}')]):
 a=execute('legacy-candidate-'+str(i),['./jp']+args,input=data);b=execute('legacy-baseline-'+str(i),['./jp']+args,B,input=data)
 checks.append({'id':'legacy-compare-'+str(i),'passed':(a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr),'candidate_code':a.returncode,'baseline_code':b.returncode})
base={str(p.relative_to(B)):hashlib.sha256(p.read_bytes()).hexdigest() for p in B.rglob('*') if p.is_file() and p.name!='jp'}
cand={str(p.relative_to(C)):hashlib.sha256(p.read_bytes()).hexdigest() for p in C.rglob('*') if p.is_file() and p.name!='jp'}
added=sorted(cand.keys()-base.keys());removed=sorted(base.keys()-cand.keys());changed=sorted(k for k in base.keys()&cand.keys() if base[k]!=cand[k])
scope={'added':added,'removed':removed,'changed':changed,'passed':added==['jp_test.go','jsonl.go','test/cases/jsonl.bats'] and removed==[] and changed==['README.md','jp.go'],'candidate_file_sha256':cand}
(V/'scope-verification.json').write_text(json.dumps(scope,indent=2))
(V/'verification-commands.json').write_text(json.dumps(results,indent=2));(V/'cli-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2))
print(json.dumps({'commands':len(results),'checks':len(checks),'failed':[c for c in checks if not c['passed']],'scope_passed':scope['passed']},ensure_ascii=False,indent=2))
