import hashlib
import json
import os
import pathlib
import select
import shutil
import subprocess

V = pathlib.Path(__file__).resolve().parent
ROOT = V.parent.parent
W = V / 'snapshot-copy'
BIN = str(W / 'jp')
ENV = dict(os.environ)
ENV.pop('JP_UNQUOTED', None)
results = []

def check(group, name, data, args, code, out, stderr=None, env=None):
    p = subprocess.run([BIN] + args, input=data, stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, env=env or ENV, timeout=15)
    passed = p.returncode == code and (out is None or p.stdout == out)
    if stderr is not None:
        passed = passed and all(s.encode() in p.stderr for s in stderr)
    results.append(dict(group=group, name=name, args=args, input_bytes=len(data),
                        input_sha256=hashlib.sha256(data).hexdigest(),
                        expected_code=code, actual_code=p.returncode,
                        expected_stdout=out.decode(errors='replace') if out is not None else None,
                        actual_stdout=p.stdout.decode(errors='replace'),
                        stderr=p.stderr.decode(errors='replace'), passed=passed))

check('input_and_framing', 'LF CRLF whitespace final record', b'\n  \t\r\n12\r\ntrue\nnull\n"x"\n[1]\n{}', ['--jsonl','@'], 0, b'12\ntrue\nnull\n"x"\n[1]\n{}\n')
for data in [b'{}{}\n', b'{} garbage\n']:
    check('input_and_framing','one JSON value',data,['--jsonl','@'],2,b'', ['line 1','invalid JSON'])
(V/'input.jsonl').write_bytes(b'{"a":1}\r\n{"a":2}')
(V/'expression.txt').write_text('a')
for flag in ['-f','--filename']:
    check('input_and_framing',flag,b'',[ '--jsonl',flag,str(V/'input.jsonl'),'a'],0,b'1\n2\n')
for flag in ['-e','--expr-file']:
    check('expressions_and_streaming',flag,b'{"a":1}\n',[ '--jsonl',flag,str(V/'expression.txt')],0,b'1\n')
p = subprocess.Popen([BIN,'--jsonl','a'], stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=ENV)
p.stdin.write(b'{"a":1}\n'); p.stdin.flush()
ready = bool(select.select([p.stdout],[],[],3)[0]); first = p.stdout.readline() if ready else b''
results.append(dict(group='expressions_and_streaming',name='output before EOF',passed=ready and first==b'1\n',actual_stdout=first.decode(),stdin_open=True))
p.stdin.close(); p.wait(timeout=5)
check('output_format_and_flags','compact null and ordered',b'{"x":null}\n{"x":[1,2]}\n',['--jsonl','-c','x'],0,b'null\n[1,2]\n')
for flags in [['--ast'],['-u'],['--unquoted']]:
    check('output_format_and_flags','conflict '+str(flags),b'{}\n',['--jsonl']+flags+['@'],1,b'')
check('output_format_and_flags','env true',b'{}\n',['--jsonl','@'],1,b'',env=dict(ENV,JP_UNQUOTED='true'))
check('output_format_and_flags','env false',b'{}\n',['--jsonl','@'],0,b'{}\n',env=dict(ENV,JP_UNQUOTED='false'))
check('output_format_and_flags','explicit false overrides env',b'{}\n',['--jsonl','--unquoted=false','@'],0,b'{}\n',env=dict(ENV,JP_UNQUOTED='true'))
data=b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n'
check('record_errors','parse stop',data,['--jsonl','name'],2,b'"Ada"\n',['line 2','invalid JSON'])
check('record_errors','parse skip',data,['--jsonl','--on-error=skip','name'],2,b'"Ada"\n"Lin"\n',['line 2','invalid JSON'])
for policy in ['stop','skip']:
    check('record_errors','evaluation '+policy,b'"ok"\n12\n"after"\n',['--jsonl','--on-error='+policy,'length(@)'],2,b'2\n'+(b'5\n' if policy=='skip' else b''),['line 2','evaluation error'])
    check('record_errors','overlong '+policy,b'12\r\n345\r\n6',['--jsonl','--on-error='+policy,'--max-record-bytes=2','@'],2,b'12\n'+(b'6\n' if policy=='skip' else b''),['line 2','too long'])
check('record_errors','overlong EOF must diagnose',b' '*65537,['--jsonl','--max-record-bytes=2','@'],2,b'', ['line 1','too long'])
for n in [1,2,65535,65536,65537]:
    check('byte_limit','exact N LF '+str(n),b'0'+b' '*(n-1)+b'\n',['--jsonl','--max-record-bytes='+str(n),'@'],0,b'0\n')
    check('byte_limit','N+1 LF '+str(n),b'0'+b' '*n+b'\n',['--jsonl','--max-record-bytes='+str(n),'@'],2,b'', ['too long'])
    check('byte_limit','exact N CRLF '+str(n),b'0'+b' '*(n-1)+b'\r\n',['--jsonl','--max-record-bytes='+str(n),'@'],0,b'0\n')
check('byte_limit','raw UTF8 bytes', '"é"\n'.encode(),['--jsonl','--max-record-bytes=3','@'],2,b'', ['too long'])
check('byte_limit','bounded discard recovery',b' '*200000+b'\n0\n',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],2,b'0\n',['line 1','too long'])
check('byte_limit','overlong whitespace at EOF',b' '*65537,['--jsonl','--on-error=skip','--max-record-bytes=2','@'],2,b'', ['line 1','too long'])
for n,code in [('0',1),('67108865',1),('-1',1),('x',1),('67108864',0)]:
    check('byte_limit','range '+n,b'0\n',['--jsonl','--max-record-bytes='+n,'@'],code,b'0\n' if code==0 else None)
for n in [10485776,10485777]:
    check('byte_limit','default '+str(n),b'0'+b' '*(n-1)+b'\n',['--jsonl','@'],0 if n==10485776 else 2,b'0\n' if n==10485776 else b'',['too long'] if n!=10485776 else None)
check('fatal_errors','empty input',b'',['--jsonl','@'],0,b'')
for args in [['--jsonl','['],['--jsonl','-e',str(V/'missing')],['--jsonl','-f',str(V/'missing'),'@'],['--jsonl','--on-error=bad','@'],['--jsonl','--unknown','@'],['--on-error=stop','@'],['--max-record-bytes=2','@']]:
    check('fatal_errors','invalid option expression or file '+str(args),b'{}\n',args,1,None)
check('fatal_errors','serialization cannot be skipped',b'[1e308,1e308]\n[1,2]\n',['--jsonl','--on-error=skip','sum(@)'],3,b'',['serialization error'])
with open('/dev/full','wb') as full:
    p=subprocess.run([BIN,'--jsonl','--on-error=skip','@'],input=b'0\n',stdout=full,stderr=subprocess.PIPE,env=ENV)
    results.append(dict(group='fatal_errors',name='output failure /dev/full',actual_code=p.returncode,stderr=p.stderr.decode(),passed=p.returncode==3))
base=V/'baseline-copy'
shutil.copytree(ROOT/'case_snapshot/setups/jp',base,dirs_exist_ok=True)
p=subprocess.run(['go','build','-o',str(V/'baseline-jp'),'./...'],cwd=base,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
(V/'baseline-build.log').write_text(p.stdout)
for flags,expr,data in [([], 'a',b'{"a":[1,2]}'),(['-c'],'a',b'{"a":[1,2]}'),(['-u'],'a',b'{"a":"hi"}'),([], 'missing',b'{}'),([], '@',b'bad'),([], '[',b'{}'),(['--ast'],'a',b'{}'),([], 'sort(@)',b'[3,1,2]')]:
    a=subprocess.run([BIN]+flags+[expr],input=data,capture_output=True,env=ENV)
    b=subprocess.run([str(V/'baseline-jp')]+flags+[expr],input=data,capture_output=True,env=ENV)
    results.append(dict(group='legacy_compatibility',name=str(flags)+expr,passed=(a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr),candidate_code=a.returncode,baseline_code=b.returncode))
(V/'acceptance-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
for group in sorted(set(x['group'] for x in results)):
    xs=[x for x in results if x['group']==group]
    print(group, 'passed',sum(x['passed'] for x in xs),'/',len(xs))
    for x in xs:
        if not x['passed']:print('COUNTEREXAMPLE',json.dumps(x,ensure_ascii=False))
