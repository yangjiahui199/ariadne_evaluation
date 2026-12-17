import datetime
import hashlib
import json
import os
import pathlib
import selectors
import subprocess

V = pathlib.Path(__file__).resolve().parent
B = V.parents[1]
C = V / 'candidate-worktree'
O = V / 'baseline-worktree'
results = []
env = dict(os.environ, JP_UNQUOTED='false', TMPDIR=str(V / 'tmp'))
(V / 'tmp').mkdir(exist_ok=True)

def command(name, argv, cwd=C):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    p = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, timeout=120)
    (V / (name + '.log')).write_bytes(p.stdout + b'\n--- STDERR ---\n' + p.stderr)
    results.append(dict(id=name, command=argv, cwd=str(cwd.relative_to(B)),
                        started_at=started, exit_code=p.returncode,
                        log='collection/verification/' + name + '.log'))
    return p

command('candidate-build', ['make', 'build'])
command('candidate-unit', ['go', 'test', '-count=1', '-v', '-coverprofile=' + str(V / 'candidate.cover'), './...'])
command('candidate-test', ['make', 'test'])
command('baseline-build', ['make', 'build'], O)
command('baseline-test', ['make', 'test'], O)

baseline_files = {p.relative_to(O).as_posix(): p for p in O.rglob('*') if p.is_file() and p.name != 'jp'}
candidate_files = {p.relative_to(C).as_posix(): p for p in C.rglob('*') if p.is_file() and p.name != 'jp'}
changed = [name for name in sorted(set(baseline_files) | set(candidate_files))
           if name not in baseline_files or name not in candidate_files or
           baseline_files[name].read_bytes() != candidate_files[name].read_bytes()]
allowed = {'jp.go', 'README.md', 'jsonl.go', 'jp_test.go', 'test/cases/jsonl.bats'}
scope = dict(changed=changed, protected_files_unchanged=not (set(changed) - allowed),
             copied_source_hashes={name: hashlib.sha256(candidate_files[name].read_bytes()).hexdigest()
                                   for name in changed})
(V / 'scope-inspection.json').write_text(json.dumps(scope, indent=2) + '\n')

def check(name, args, data=b'', code=0, out=None, err_parts=(), extra_env=None, binary=C/'jp'):
    e = dict(env, **(extra_env or {}))
    p = subprocess.run([str(binary), *args], input=data, cwd=C, env=e,
                       capture_output=True, timeout=15)
    ok = p.returncode == code and (out is None or p.stdout == out) and all(s.encode() in p.stderr for s in err_parts)
    results.append(dict(id=name, args=args, input_bytes=len(data), expected_exit=code,
                        actual_exit=p.returncode, stdout=p.stdout.decode(errors='replace'),
                        stderr=p.stderr.decode(errors='replace'), passed=ok))

check('framing-values', ['--jsonl','@'], b'\n \t\r\n12\r\ntrue\nnull\n"x"\n[1,2]\n{"a":1}', out=b'12\ntrue\nnull\n"x"\n[1,2]\n{"a":1}\n')
for junk in [b'{}{}\n', b'{} trailing\n', b'1 2\n']:
    check('reject-extra-json-'+str(len(junk)), ['--jsonl','@'], junk, 2, b'', ('line 1','parse error'))
input_path=V/'input.jsonl'
input_path.write_bytes(b'{"name":"Ada"}\r\n{"name":"Lin"}')
expr_path=V/'expr.txt'
expr_path.write_text('name')
for flag in ['-f','--filename']:
    check('filename-'+flag, ['--jsonl',flag,str(input_path),'name'], out=b'"Ada"\n"Lin"\n')
for flag in ['-e','--expr-file']:
    check('expr-'+flag, ['--jsonl',flag,str(expr_path)], b'{"name":"Ada"}\n', out=b'"Ada"\n')
check('compact-null', ['--jsonl','-c','missing'], b'{}\n', out=b'null\n')
for flag in ['--ast','-u','--unquoted']:
    check('conflict-'+flag, ['--jsonl',flag,'@'], b'{}\n',1,b'')
check('unquoted-env-true', ['--jsonl','@'], b'{}\n',1,b'', extra_env={'JP_UNQUOTED':'true'})
check('unquoted-explicit-false', ['--jsonl','--unquoted=false','@'], b'{}\n',out=b'{}\n',extra_env={'JP_UNQUOTED':'true'})

data=b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n'
check('record-stop',['--jsonl','name'],data,2,b'"Ada"\n',('line 2','parse error'))
check('record-skip',['--jsonl','--on-error=skip','name'],data,2,b'"Ada"\n"Lin"\n',('line 2','parse error'))
check('evaluation-stop',['--jsonl','sort(@)'],b'[2,1]\n{}\n[4,3]\n',2,b'[1,2]\n',('line 2','evaluation error'))
check('evaluation-skip',['--jsonl','--on-error=skip','sort(@)'],b'[2,1]\n{}\n[4,3]\n',2,b'[1,2]\n[3,4]\n',('line 2','evaluation error'))
check('bytes-n-nplus1-crlf',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'12\r\n345\r\n6',2,b'12\n6\n',('line 2','record too long'))
check('bytes-whitespace',['--jsonl','--max-record-bytes=3','--on-error=skip','@'],b'1\n    \n2\n',2,b'1\n2\n',('line 2','record too long'))
check('bytes-raw-utf8',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),2,b'',('record too long',))
check('bytes-raw-spaces',['--jsonl','--max-record-bytes=3','@'],b' 12 \n',2,b'',('record too long',))
check('bytes-bounded-recovery',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'x'*2000000+b'\n1\n',2,b'1\n',('line 1','record too long'))
for n,code in [(1,0),(67108864,0),(0,1),(-1,1),(67108865,1)]:
    check('bytes-option-'+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'1\n',code,b'1\n' if code==0 else b'')
for s in ['abc','1.5','999999999999999999999999']:
    check('bytes-option-'+s,['--jsonl','--max-record-bytes='+s,'@'],b'1\n',1)
N=10485776
check('default-n',['--jsonl','length(@)'],b'"'+b'x'*(N-2)+b'"\n',0,str(N-2).encode()+b'\n')
check('default-nplus1',['--jsonl','length(@)'],b'"'+b'x'*(N-1)+b'"\n',2,b'',('record too long',))
check('empty-input',['--jsonl','@'],out=b'')
for args in [['--jsonl','--on-error=invalid','@'],['--jsonl','['],['--jsonl','-e',str(V/'absent-expression')],['--jsonl','-f',str(V/'absent-input'),'@'],['--on-error=stop','@'],['--max-record-bytes=10485776','@']]:
    check('fatal-option-'+str(len(results)),args,b'{}\n',1)
for policy in ['stop','skip']:
    check('fatal-serialization-'+policy,['--jsonl','--on-error='+policy,'sum(@)'],b'[1e308,1e308]\n',3,b'',('marshalling',))

p=subprocess.Popen([str(C/'jp'),'--jsonl','name'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=C,env=env)
p.stdin.write(b'{"name":"Ada"}\n');p.stdin.flush()
sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ)
ready=bool(sel.select(2));line=p.stdout.readline() if ready else b''
results.append(dict(id='output-before-eof',passed=ready and line==b'"Ada"\n',stdout=line.decode(),stdin_open=True))
p.stdin.close();p.wait(timeout=5);sel.close()

# Compare query behavior using equally named binaries to avoid argv[0] usage differences.
for args,data in [(['foo'],b'{"foo":"bar"}'),(['-c','@'],b'{"a":1}'),(['sort(@)'],b'[3,1]'),(['@'],b'{bad'),(['['],b'{}'),(['--nope'],b'')]:
    a=subprocess.run([str(O/'jp'),*args],input=data,capture_output=True,env=env)
    c=subprocess.run([str(C/'jp'),*args],input=data,capture_output=True,env=env)
    results.append(dict(id='legacy-compare-'+str(len(results)),args=args,
        baseline_exit=a.returncode,candidate_exit=c.returncode,
        baseline_stdout=a.stdout.decode(),candidate_stdout=c.stdout.decode(),
        baseline_stderr=a.stderr.decode(),candidate_stderr=c.stderr.decode(),
        passed=(a.returncode,a.stdout,a.stderr)==(c.returncode,c.stdout,c.stderr)))
(V/'acceptance-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(command_results=[x for x in results if 'command' in x],
    checks=len([x for x in results if 'passed' in x]),failed=[x for x in results if x.get('passed') is False],scope=scope),ensure_ascii=False,indent=2))
