import pathlib,json,subprocess,os,datetime,hashlib,shutil,select
v=pathlib.Path.cwd();b=v.parent.parent;c=v/'candidate-workspace';base=v/'baseline-workspace'
(v/'tmp').mkdir(exist_ok=True);(v/'logs').mkdir(exist_ok=True)
env=os.environ.copy();env.update(TMPDIR=str(v/'tmp'),GOTMPDIR=str(v/'tmp'),GOCACHE=str(v/'go-cache'),GOPROXY='off',GOSUMDB='off',GOFLAGS='-buildvcs=false');env.pop('JP_UNQUOTED',None)
records=[]
def run(name,args,cwd=c,timeout=120):
 start=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
 p=subprocess.run(args,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 (v/'logs'/f'{name}.stdout').write_bytes(p.stdout);(v/'logs'/f'{name}.stderr').write_bytes(p.stderr)
 records.append(dict(name=name,argv=args,cwd=str(cwd),started_at=start,finished_at=datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z'),exit_code=p.returncode,stdout=f'collection/verification/logs/{name}.stdout',stderr=f'collection/verification/logs/{name}.stderr'))
 print(name,p.returncode,p.stdout.decode(errors='replace')[-220:]);return p
# Original unit-test was already completed; preserve its existing stdout/stderr.
records.append(dict(name='original-unit-test',argv=['go','test','-count=1','-v','-coverprofile=collector-original-coverage.out','./...'],cwd=str(c),started_at=None,finished_at=None,exit_code=0,stdout='collection/verification/logs/original-unit-test.stdout',stderr='collection/verification/logs/original-unit-test.stderr'))
profile=(c/'collector-original-coverage.out').read_text().splitlines()[1:]
total=sum(int(l.split()[1]) for l in profile); covered=sum(int(l.split()[1]) for l in profile if int(l.split()[2])>0)
(v/'logs/original-coverage.stdout').write_text(json.dumps({'total_statements':total,'covered_statements':covered,'coverage_percent':covered/total*100})+'\n')
(v/'logs/original-coverage.stderr').write_text('')
run('candidate-build',['make','build'])
run('candidate-make-test',['make','test'])
run('baseline-build',['make','build'],base)
# Prove that the run's archived patch produces the delivered candidate bytes.
r=v/'reconstructed-workspace';shutil.copytree(b/'case_snapshot/setups/jp',r)
patch=b/'evidences/dev-flow/implementations/changes.diff'
allowed={'jp.go','README.md','jsonl.go','jp_test.go','test/cases/jsonl.bats'}
for line in patch.read_text().splitlines():
 if line.startswith('diff --git '):assert line.split()[2][2:] in allowed and line.split()[3][2:] in allowed
p=run('archived-patch-apply',['git','apply',str(patch)],r)
match={f:(r/f).read_bytes()==(c/f).read_bytes() for f in allowed}
(v/'patch-comparison.json').write_text(json.dumps({'patch':str(patch.relative_to(b)),'exit_code':p.returncode,'matches':match},indent=2)+'\n')
checks=[]
def check(name,args,data=b'',rc=0,out=None,err_parts=(),extra_env=None):
 e=env.copy();e.update(extra_env or {})
 p=subprocess.run([str(c/'jp')]+args,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=e,cwd=c,timeout=20)
 passed=p.returncode==rc and (out is None or p.stdout==out) and all(s.encode() in p.stderr for s in err_parts)
 checks.append(dict(name=name,args=args,input_bytes=len(data),input_sha256=hashlib.sha256(data).hexdigest(),exit_code=p.returncode,expected_exit_code=rc,stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'),passed=passed));return p
check('framing-values',['--jsonl','@'],b'\n \t\r\n{"a":1}\r\n[1,2]\ntrue\nnull\n"x"\n12',out=b'{"a":1}\n[1,2]\ntrue\nnull\n"x"\n12\n')
for bad in [b'{}{}\n',b'{} x\n']:
 check('single-value-'+str(bad),['--jsonl','@'],bad,rc=2,out=b'',err_parts=['line 1','parse error'])
data=b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n'
for mode in ['stop','skip']:
 check('record-parse-'+mode,['--jsonl','--on-error='+mode,'name'],data,rc=2,out=b'"Ada"\n'+(b'"Lin"\n' if mode=='skip' else b''),err_parts=['line 2','parse error'])
for mode in ['stop','skip']:
 check('record-eval-'+mode,['--jsonl','--on-error='+mode,'length(@)'],b'"ok"\nnull\n"next"\n',rc=2,out=b'2\n'+(b'4\n' if mode=='skip' else b''),err_parts=['line 2','evaluation error'])
check('compact',['--jsonl','-c','@'],b'{"a":[1,2]}\n',out=b'{"a":[1,2]}\n')
check('ast-conflict',['--jsonl','--ast','@'],rc=1)
check('unquoted-conflict',['--jsonl','-u','@'],rc=1)
check('env-unquoted-conflict',['--jsonl','@'],rc=1,extra_env={'JP_UNQUOTED':'true'})
check('env-unquoted-false',['--jsonl','@'],b'{}\n',out=b'{}\n',extra_env={'JP_UNQUOTED':'false'})
(c/'collector-input').write_bytes(b'{"a":1}\r\n{"a":2}')
(c/'collector-expr').write_text('a')
for fflag in ['-f','--filename']:
 for eflag in ['-e','--expr-file']:
  check('file-'+fflag+'-'+eflag,['--jsonl',fflag,str(c/'collector-input'),eflag,str(c/'collector-expr')],out=b'1\n2\n')
for N in [1,2,4094,4095,4096,8191,10485776]:
 # JSON number plus raw whitespace makes the exact byte count unambiguous.
 for term in [b'\n',b'\r\n',b'']:
  check('boundary-'+str(N)+'-'+repr(term),['--jsonl','--max-record-bytes='+str(N),'@'],b'1'+b' '*(N-1)+term,out=b'1\n')
 check('over-and-recover-'+str(N),['--jsonl','--on-error=skip','--max-record-bytes='+str(N),'@'],b'1'+b' '*N+b'\r\n1\n',rc=2,out=b'1\n',err_parts=['line 1','record too long'])
check('overlong-blank',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'   \n1\n',rc=2,out=b'1\n',err_parts=['line 1','record too long'])
check('raw-utf8-bytes',['--jsonl','--on-error=skip','--max-record-bytes=3','@'],'"é"\n1\n'.encode(),rc=2,out=b'1\n',err_parts=['record too long'])
check('default-exact',['--jsonl','@'],b'1'+b' '*(10485776-1)+b'\n',out=b'1\n')
check('default-over',['--jsonl','@'],b'1'+b' '*10485776+b'\n',rc=2,out=b'',err_parts=['record too long'])
for value in ['0','67108865','abc','-1','1.5']:
 check('invalid-byte-limit-'+value,['--jsonl','--max-record-bytes='+value,'@'],rc=1)
check('max-valid-limit',['--jsonl','--max-record-bytes=67108864','@'],b'1\n',out=b'1\n')
for args in [['--jsonl','--on-error=ignore','@'],['--jsonl','['],['--jsonl','-e',str(c/'missing')],['--jsonl','--on-error=skip','-f',str(c/'missing'),'@'],['--on-error=skip','@'],['--max-record-bytes=2','@']]:check('fatal-'+str(args),args,rc=1)
check('empty',['--jsonl','@'],out=b'')
check('serialization-fatal',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n[1,2]\n',rc=3,out=b'',err_parts=['marshalling'])
# Actual CLI pipe kept open until after the first output.
p=subprocess.Popen([str(c/'jp'),'--jsonl','name'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,cwd=c)
p.stdin.write(b'{"name":"Ada"}\n');p.stdin.flush();ready=select.select([p.stdout],[],[],5)[0];first=p.stdout.readline() if ready else b'';p.stdin.write(b'{"name":"Lin"}\n');p.stdin.close();p.stdin=None;rest,stderr=p.communicate(timeout=10)
checks.append(dict(name='cli-before-eof',first_output=first.decode(),rest=rest.decode(),stderr=stderr.decode(),exit_code=p.returncode,passed=first==b'"Ada"\n' and rest==b'"Lin"\n' and p.returncode==0))
# Compare old CLI outputs directly with the pristine case setup executable.
for args,inp in [(['foo'],b'{"foo":"bar"}'),(['-c','foo'],b'{"foo":["a","b"]}'),(['-u','foo'],b'{"foo":"bar"}'),(['--ast','foo'],b''),(['foo'],b'{bad'),(['sort(@)'],b'[3,1,2]')]:
 ps=[subprocess.run([str(root/'jp')]+args,input=inp,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=root,env=env) for root in [base,c]]
 checks.append(dict(name='legacy-'+str(args),args=args,passed=(ps[0].returncode,ps[0].stdout,ps[0].stderr)==(ps[1].returncode,ps[1].stdout,ps[1].stderr),baseline=dict(exit_code=ps[0].returncode,stdout=ps[0].stdout.decode(),stderr=ps[0].stderr.decode()),candidate=dict(exit_code=ps[1].returncode,stdout=ps[1].stdout.decode(),stderr=ps[1].stderr.decode())))
(v/'behavior-checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n');(v/'verification-commands.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n');print('BEHAVIOR',len(checks),'FAILED',[x['name'] for x in checks if not x['passed']])
