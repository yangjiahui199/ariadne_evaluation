import hashlib
import json
import os
from pathlib import Path
import select
import subprocess

V = Path(__file__).resolve().parent
B = V.parent.parent
S = V / 'snapshot-copy'
env = dict(os.environ)
env.pop('JP_UNQUOTED', None)
env['GOPROXY'] = 'off'
env['GOSUMDB'] = 'off'
env['GOFLAGS'] = '-buildvcs=false'
results = []

def record(group, name, passed, **facts):
    results.append(dict(group=group, name=name, passed=bool(passed), **facts))

def command(name, argv, cwd=S):
    try:
        p = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=45)
    except subprocess.TimeoutExpired as e:
        p = subprocess.CompletedProcess(argv,124,(e.stdout or b'').decode() if isinstance(e.stdout,bytes) else e.stdout or '', (e.stderr or b'').decode() if isinstance(e.stderr,bytes) else e.stderr or '')
    (V / (name + '.log')).write_text('argv=' + json.dumps(argv) + '\nexit_code=' + str(p.returncode) + '\n' + p.stdout + '\nSTDERR\n' + p.stderr)
    return p

for name, argv in [('make-build', ['make', 'build']), ('go-build', ['go', 'build', '-o', 'jp', '.']), ('go-unit', ['go', 'test', './...', '-count=1', '-coverprofile=collector-coverage.out']), ('make-test', ['make', 'test'])]:
    p = command(name, argv)
    record('scope_docs_and_test_coverage', name, p.returncode == 0, exit_code=p.returncode, log=name + '.log')

def cli(group, name, args, data=b'', expected_code=0, expected_out=None, error_parts=(), extra_env=None):
    e = dict(env)
    if extra_env:
        e.update(extra_env)
    p = subprocess.run([str(S / 'jp')] + args, input=data, env=e, capture_output=True, timeout=15)
    out, err = p.stdout.decode(errors='replace'), p.stderr.decode(errors='replace')
    good = p.returncode == expected_code and (expected_out is None or out == expected_out) and all(part in err for part in error_parts)
    record(group, name, good, args=args, input_bytes=len(data), expected_code=expected_code, actual_code=p.returncode, expected_stdout=expected_out, stdout=out[:2000], stderr=err[:2000])

cli('input_and_framing', 'LF CRLF final no LF', ['--jsonl','a'], b'{"a":1}\n \r\n{"a":2}\r\n{"a":3}', expected_out='1\n2\n3\n')
cli('input_and_framing', 'physical line and multiple values', ['--jsonl','--on-error=skip','@'], b'\n {}{}\n1\n', 2, '1\n', ('line 2','invalid-json'))
cli('input_and_framing', 'trailing junk', ['--jsonl','@'], b'{}garbage\n', 2, '', ('line 1','invalid-json'))
f = V / 'input.jsonl'
f.write_bytes(b'{"a":4}\r\n{"a":5}')
for flag in ['-f','--filename']:
    cli('input_and_framing', flag, ['--jsonl',flag,str(f),'a'], expected_out='4\n5\n')
expr = V / 'expression.txt'
expr.write_text('a')
for flag in ['-e','--expr-file']:
    cli('expressions_and_streaming', flag, ['--jsonl',flag,str(expr)], b'{"a":7}\n', expected_out='7\n')
p = subprocess.Popen([str(S/'jp'),'--jsonl','a'], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
p.stdin.write(b'{"a":8}\n'); p.stdin.flush()
ready = select.select([p.stdout],[],[],3)[0]
first = p.stdout.readline() if ready else b''
record('expressions_and_streaming','output before EOF',first==b'8\n',stdin_open=p.stdin is not None,first_result=first.decode())
p.stdin.close(); p.wait(timeout=5)
text = (S/'jsonl.go').read_text()
record('expressions_and_streaming','compile once outside record loop',text.count('jmespath.Compile(')==1 and 'bufio.NewReaderSize' in text and 'ReadSlice' in text)
cli('output_format_and_flags','compact and null',['--jsonl','-c','a'],b'{"a":{"x":[1,2]}}\n{}\n',expected_out='{"x":[1,2]}\nnull\n')
for flag in ['--ast','-u','--unquoted']:
    cli('output_format_and_flags',flag,['--jsonl',flag,'@'],b'{}\n',1,'')
cli('output_format_and_flags','JP_UNQUOTED true',['--jsonl','@'],b'{}\n',1,'',extra_env={'JP_UNQUOTED':'true'})
cli('output_format_and_flags','JP_UNQUOTED false',['--jsonl','@'],b'{}\n',0,'{}\n',extra_env={'JP_UNQUOTED':'false'})
for policy, out in [('stop','"Ada"\n'),('skip','"Ada"\n"Lin"\n')]:
    cli('record_errors','invalid JSON '+policy,['--jsonl','--on-error='+policy,'name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,out,('line 2','invalid-json'))
    cli('record_errors','evaluation '+policy,['--jsonl','--on-error='+policy,'length(a)'],b'{"a":[]}\n{"a":1}\n{"a":[1]}\n',2,'0\n'+('1\n' if policy=='skip' else ''),('line 2','evaluation-error'))
cli('record_errors','too long skip',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'12\r\n345\r\n6',2,'12\n6\n',('line 2','record-too-long'))
for n in [1,2,7,65535,65536]:
    data=b'"'+b'a'*(n-2)+b'"' if n>=2 else b'0'
    cli('byte_limit','N exact '+str(n),['--jsonl','--max-record-bytes='+str(n),'length(@)' if n>=2 else '@'],data+b'\r\n',0,str(n-2 if n>=2 else 0)+'\n')
cli('byte_limit','N+1',['--jsonl','--max-record-bytes=2','@'],b'123\n',2,'',('record-too-long',))
cli('byte_limit','overlong whitespace',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'   \n1\n',2,'1\n',('line 1','record-too-long'))
cli('byte_limit','discard large record and recover',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b' '*200000+b'\n1\n',2,'1\n',('line 1','record-too-long'))
cli('byte_limit','overlong EOF exactly read buffer',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b' '*65536,2,'',('record-too-long',))
cli('byte_limit','UTF8 bytes',['--jsonl','--max-record-bytes=4','@'],'"é"\n'.encode(),0,'"é"\n')
cli('byte_limit','UTF8 N+1',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),2,'',('record-too-long',))
cli('byte_limit','default exact',['--jsonl','length(@)'],b'"'+b'a'*(10485776-2)+b'"\n',0,str(10485776-2)+'\n')
cli('byte_limit','default exceeded',['--jsonl','length(@)'],b'"'+b'a'*(10485776-1)+b'"\n',2,'',('record-too-long',))
for val in ['0','67108865','abc']:
    cli('byte_limit','invalid limit '+val,['--jsonl','--max-record-bytes='+val,'@'],b'',1,'')
cli('byte_limit','maximum valid',['--jsonl','--max-record-bytes=67108864','@'],b'1\n',0,'1\n')
cli('fatal_errors','empty input',['--jsonl','@'],expected_out='')
for args in [['--jsonl','--on-error=bad','@'],['--jsonl','--on-error=skip','['],['--jsonl','--on-error=skip','-e',str(V/'missing-expression')],['--jsonl','--on-error=skip','-f',str(V/'missing-input'),'@'],['--on-error=stop','@'],['--max-record-bytes=2','@'],['--jsonl','--unknown','@']]:
    cli('fatal_errors','invalid/fatal '+str(args),args,b'{}\n',1)
cli('fatal_errors','serialization failure skip',['--jsonl','--on-error=skip','sum(a)'],b'{"a":[1e308,1e308]}\n',3,'')
cli('fatal_errors','stream read directory',['--jsonl','--on-error=skip','-f',str(S),'@'],b'',3,'')
with open('/dev/full','wb') as full:
    p = subprocess.run([str(S/'jp'),'--jsonl','--on-error=skip','@'],input=b'{}\n',stdout=full,stderr=subprocess.PIPE,env=env,timeout=10)
record('fatal_errors','output write failure /dev/full',p.returncode==3,expected_code=3,actual_code=p.returncode,stderr=p.stderr.decode())

# Read-only comparison of the archived delivery against this run's initial case.
initial = B/'case_snapshot/setups/jp'
changed=[]; protected=[]
for p in initial.rglob('*'):
    if p.is_file():
        rel=p.relative_to(initial); q=B/'evidences/delivery-snapshots/jp-jsonl'/rel
        if not q.exists() or p.read_bytes()!=q.read_bytes():
            changed.append(str(rel))
            if str(rel) not in ['jp.go','README.md']:protected.append(str(rel))
record('scope_docs_and_test_coverage','file scope',not protected,changed=changed,protected_differences=protected)
record('legacy_compatibility','protected original tests preserved',not protected,protected_differences=protected)
legacy=(V/'baseline-copy'); import shutil
shutil.copytree(initial,legacy)
command('baseline-build',['go','build','-o','jp','.'],legacy)
for args, data in [(['a'],b'{"a":1}'),(['-c','@'],b'{"a":[1,2]}'),(['-u','a'],b'{"a":"x"}'),(['missing'],b'{}'),(['['],b'{}'),(['--ast','a'],b'{}'),(['@'],b'bad')]:
    old=subprocess.run([str(legacy/'jp')]+args,input=data,capture_output=True,env=env)
    new=subprocess.run([str(S/'jp')]+args,input=data,capture_output=True,env=env)
    record('legacy_compatibility','legacy '+str(args),(old.returncode,old.stdout,old.stderr)==(new.returncode,new.stdout,new.stderr),baseline_code=old.returncode,candidate_code=new.returncode)
report={'source_archive':'evidences/delivery-snapshots/jp-jsonl','results':results,'groups':{g:all(x['passed'] for x in results if x['group']==g) for g in set(x['group'] for x in results)}}
(V/'independent-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report['groups'],ensure_ascii=False));print('failed',[(r['group'],r['name']) for r in results if not r['passed']])
