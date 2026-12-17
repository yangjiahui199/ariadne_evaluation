import json, pathlib, shutil, subprocess, os, hashlib, select, time, re

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
C = V / 'candidate-copy'
O = V / 'baseline-copy'
S = B / 'evidences/delivery-snapshots/jp-jsonl'
for src, dst in [(S, C), (B / 'case_snapshot/setups/jp', O)]:
    if not dst.exists():
        shutil.copytree(src, dst)
env = os.environ.copy()
env.pop('JP_UNQUOTED', None)
env.update(GOCACHE=str(V/'go-cache'), GOPATH=str(V/'go-path'), TMPDIR=str(V/'tmp'))
(V/'tmp').mkdir(exist_ok=True)
results = []
def command(name, args, cwd=C):
    r = subprocess.run(args, cwd=cwd, env=env, capture_output=True, timeout=120)
    log = {'command': args, 'cwd': str(cwd.relative_to(B)), 'exit_code': r.returncode,
           'stdout': r.stdout.decode(errors='replace'), 'stderr': r.stderr.decode(errors='replace')}
    (V/(name+'.json')).write_text(json.dumps(log, ensure_ascii=False, indent=2))
    print(name, r.returncode, (r.stdout+r.stderr).decode(errors='replace')[-180:], flush=True)
    return r
command('make-build', ['make','build'])
command('unit-coverage', ['go','test','-count=1','-coverprofile='+str(V/'coverage.out'),'./...'])
command('make-test', ['make','test'])
command('baseline-build', ['make','build'], O)

def check(group, name, args, data, code=0, out=None, err=None, extra_env=None):
    e=env.copy();e.update(extra_env or {})
    r=subprocess.run([str(C/'jp')]+args,input=data,capture_output=True,env=e,timeout=20)
    ok=r.returncode==code and (out is None or r.stdout==out) and (err is None or err.encode() in r.stderr)
    results.append(dict(group=group,name=name,arguments=args,input_bytes=len(data),expected_code=code,
        expected_stdout=None if out is None else out.decode(errors='replace'),expected_stderr_contains=err,
        exit_code=r.returncode,stdout=r.stdout[:500].decode(errors='replace'),stderr=r.stderr[:500].decode(errors='replace'),passed=ok))
    return r

g='input_and_framing'
check(g,'mixed framing and scalar values',['--jsonl','@'],b'1\r\n\n \t \ntrue\n"x"\nnull\n{"a":2}',out=b'1\ntrue\n"x"\nnull\n{"a":2}\n')
for data in [b'{}{}\n',b'{} junk\n',b'01\n',b'NaN\n']:
    check(g,'exactly one JSON '+repr(data),['--jsonl','@'],data,2,b'','line 1: invalid JSON')
(V/'records.jsonl').write_bytes(b'12\r\n34')
for flag in ['-f','--filename']:
    check(g,flag,[ '--jsonl',flag,str(V/'records.jsonl'),'@'],b'',out=b'12\n34\n')
g='expressions_and_streaming'
(V/'expr.txt').write_text('name')
for flag in ['-e','--expr-file']:
    check(g,flag,['--jsonl',flag,str(V/'expr.txt')],b'{"name":"Ada"}\n',out=b'"Ada"\n')
p=subprocess.Popen([str(C/'jp'),'--jsonl','name'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
p.stdin.write(b'{"name":"Ada"}\n');p.stdin.flush()
ready=bool(select.select([p.stdout],[],[],3)[0]);first=p.stdout.readline() if ready else b''
open_at_result=not p.stdin.closed
p.stdin.close();p.wait(timeout=5)
results.append(dict(group=g,name='output before stdin EOF',passed=ready and first==b'"Ada"\n' and open_at_result,stdout=first.decode(),stdin_open_at_result=open_at_result,exit_code=p.returncode))
g='output_format_and_flags'
check(g,'ordered compact and null',['--jsonl','@'],b'{"a": [1,2]}\nnull\n',out=b'{"a":[1,2]}\nnull\n')
check(g,'compact flag',['--jsonl','-c','@'],b'{"a": [1,2]}\n',out=b'{"a":[1,2]}\n')
for flag in ['--ast','-u','--unquoted']:
    check(g,'conflict '+flag,['--jsonl',flag,'@'],b'{}\n',1,b'')
check(g,'environment unquoted conflict',['--jsonl','@'],b'{}\n',1,b'',extra_env={'JP_UNQUOTED':'true'})
check(g,'disabled unquoted accepted',['--jsonl','--unquoted=false','@'],b'{}\n',out=b'{}\n')
g='record_errors'
for policy,expected in [('stop',b'"Ada"\n'),('skip',b'"Ada"\n"Lin"\n')]:
    check(g,'JSON '+policy,['--jsonl','--on-error='+policy,'name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,expected,'line 2: invalid JSON')
    check(g,'length '+policy,['--jsonl','--on-error='+policy,'--max-record-bytes=2','@'],b'12\r\n345\r\n6',2,b'12\n' if policy=='stop' else b'12\n6\n','line 2: record too long')
    check(g,'evaluation '+policy,['--jsonl','--on-error='+policy,'abs(@)'],b'-2\n{}\n-3\n',2,b'2\n' if policy=='stop' else b'2\n3\n','line 2: evaluation error')
g='byte_limit'
for data,code,out in [(b'12\n',0,b'12\n'),(b'123\n',2,b''),(b'12\r\n',0,b'12\n'),(b'12\r',2,b''),(b'   \n6\n',2,b'6\n'),('"é"\n'.encode(),2,b'')]:
    check(g,'N2 boundary '+repr(data),['--jsonl','--on-error=skip','--max-record-bytes=2','@'],data,code,out)
check(g,'raw byte UTF8 N4',['--jsonl','--max-record-bytes=4','@'],'"é"\r\n'.encode(),out='"é"\n'.encode())
for n in [0,-1,67108865]:check(g,'invalid range '+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'1\n',1,b'')
for n in [1,67108864]:check(g,'valid range '+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'1\n',out=b'1\n')
for n,code,out in [(10485776,0,b'1\n'),(10485777,2,b'')]:
    check(g,'default exact '+str(n),['--jsonl','@'],b' '*(n-1)+b'1\n',code,out)
check(g,'default overlong blank then recover',['--jsonl','--on-error=skip','@'],b' '*10485777+b'\n6\n',2,b'6\n','line 1: record too long')
check(g,'large discard recover',['--jsonl','--max-record-bytes=8','--on-error=skip','@'],b'x'*2000000+b'\n6\n',2,b'6\n','line 1: record too long')
g='fatal_errors'
check(g,'empty',['--jsonl','@'],b'',out=b'')
for args in [['--jsonl','--on-error=bogus','@'],['--jsonl','['],['--jsonl','-e',str(V/'missing')],['--jsonl','-f',str(V/'missing'),'@'],['--on-error=skip','@'],['--max-record-bytes=2','@'],['--jsonl','--max-record-bytes=abc','@'],['--jsonl','--max-record-bytes=1.5','@'],['--jsonl','--unknown','@']]:
    check(g,'option/expression/file '+repr(args),args,b'{}\n',1)
check(g,'serialization failure with skip',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n[1,2]\n',3,b'','marshalling')
g='legacy_compatibility'
cases=[(['foo'],b'{"foo": [1,2]}'),(['-c','@'],b'{"z":2,"a":1}'),(['-u','foo'],b'{"foo":"bar"}'),(['foo'],b'{}{}'),(['@'],b''),(['['],b'{}'),(['--ast','foo'],b'{}'),(['--unknown'],b'{}')]
for args,data in cases:
    a=subprocess.run([str(C/'jp')]+args,input=data,capture_output=True,env=env)
    o=subprocess.run([str(O/'jp')]+args,input=data,capture_output=True,env=env)
    results.append(dict(group=g,name=repr(args),passed=(a.returncode,a.stdout,a.stderr)==(o.returncode,o.stdout,o.stderr),candidate_code=a.returncode,baseline_code=o.returncode,candidate_stdout=a.stdout.decode(),baseline_stdout=o.stdout.decode(),candidate_stderr=a.stderr.decode(),baseline_stderr=o.stderr.decode()))
(V/'cli-checks.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
print('CLI checks',len(results),'failures',[(r['group'],r['name']) for r in results if not r['passed']],flush=True)

def files(root):return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
bf,cf=files(B/'case_snapshot/setups/jp'),files(S)
added=sorted(cf.keys()-bf.keys());removed=sorted(bf.keys()-cf.keys());changed=sorted(k for k in bf.keys()&cf.keys() if bf[k]!=cf[k])
scope={'added':added,'removed':removed,'changed':changed,'allowed_source_changes':not removed and set(changed)<= {'jp.go','README.md'} and all(k in ['jp','jp_test.go','test/cases/jsonl.bats'] or '/' not in k and re.fullmatch(r'jsonl.*\.go',k) for k in added),'generated_binary_note':'jp is the local make build artifact, not an added source file','baseline_hashes':bf,'candidate_hashes':cf}
(V/'scope-inspection.json').write_text(json.dumps(scope,ensure_ascii=False,indent=2))
