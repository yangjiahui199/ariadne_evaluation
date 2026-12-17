import pathlib, subprocess, json, os, time, selectors, hashlib
from inspect_evidence import ROOT, V

copy=V/'delivery-copy'; baseline=V/'baseline-copy'
env=os.environ.copy();env.pop('JP_UNQUOTED',None)
env.update(GOCACHE=str(V/'go-cache'),GOPATH=str(V/'go-path'),GOMODCACHE=str(V/'go-mod-cache'),GOENV='off',GOTOOLCHAIN='local',GOPROXY='off',GOSUMDB='off',GOFLAGS='-buildvcs=false')
results=[];logs=[]
def command(label,argv,cwd=copy):
    t=time.time();p=subprocess.run(argv,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180)
    dest=V/(label+'.log');dest.write_bytes(p.stdout)
    logs.append(dict(label=label,argv=argv,cwd=str(cwd.relative_to(ROOT)),exit_code=p.returncode,elapsed_seconds=time.time()-t,log=str(dest.relative_to(ROOT))))
    return p
def case(req,name,args,data=b'',out=None,code=0,err_contains=None,extra_env=None,binary=None):
    e=env.copy();e.update(extra_env or {})
    p=subprocess.run([str(binary or copy/'jp')]+args,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=e,timeout=20)
    passed=p.returncode==code and (out is None or p.stdout==out) and (err_contains is None or all(s.encode() in p.stderr for s in err_contains))
    results.append(dict(requirement_id=req,name=name,arguments=args,input_length=len(data),input_sha256=hashlib.sha256(data).hexdigest(),expected_code=code,actual_code=p.returncode,expected_stdout=None if out is None else out.decode(errors='replace'),stdout=p.stdout[:4000].decode(errors='replace'),stderr=p.stderr[:4000].decode(errors='replace'),passed=passed))
    return p

command('independent-build',['make','build'])
command('independent-unit',['go','test','-count=1','-coverprofile='+str(V/'independent-coverage.out'),'./...'])
command('independent-cover',['go','tool','cover','-func='+str(V/'independent-coverage.out')])
command('independent-functional',['make','test'])
command('independent-baseline-build',['go','build','-o','jp','.'],baseline)

case('input_and_framing','LF CRLF and final record',['--jsonl','@'],b'1\n2\r\n3',b'1\n2\n3\n')
case('input_and_framing','blank lines and physical line',['--jsonl','--on-error=skip','@'],b' \n\t\r\n1\n{}{ }\n2\n',b'1\n2\n',2,['line 4','invalid JSON'])
for data in [b'{}{}\n',b'1 garbage\n',b'{"x":}\n']:
    case('input_and_framing','one JSON value per line '+repr(data),['--jsonl','@'],data,b'',2,['line 1','invalid JSON'])
fixture=V/'input.jsonl';fixture.write_bytes(b'{"name":"Ada"}\r\n{"name":"Lin"}')
expr=V/'expression.txt';expr.write_text('name')
for flag in ['-f','--filename']:case('input_and_framing',flag,[ '--jsonl',flag,str(fixture),'name'],b'',b'"Ada"\n"Lin"\n')
for flag in ['-e','--expr-file']:case('expressions_and_streaming',flag,['--jsonl',flag,str(expr)],b'{"name":"Ada"}\n{"name":"Lin"}',b'"Ada"\n"Lin"\n')
case('expressions_and_streaming','direct expression',['--jsonl','name'],b'{"name":"Ada"}\n',b'"Ada"\n')
p=subprocess.Popen([str(copy/'jp'),'--jsonl','@'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
p.stdin.write(b'{"a":1}\n');p.stdin.flush();sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ)
ready=bool(sel.select(3));first=p.stdout.readline() if ready else b'';still_open=p.poll() is None
p.stdin.close();remaining=p.stdout.read();stderr=p.stderr.read();p.wait(timeout=10)
results.append(dict(requirement_id='expressions_and_streaming',name='first result before stdin EOF',passed=ready and first==b'{"a":1}\n' and still_open,stdout=first.decode(),stdin_open_at_observation=still_open,actual_code=p.returncode,stderr=stderr.decode()))
case('output_format_and_flags','compact order and null',['--jsonl','@'],b'{"a": [1, 2]}\nnull\ntrue\n',b'{"a":[1,2]}\nnull\ntrue\n')
case('output_format_and_flags','compact flag',['--jsonl','-c','missing'],b'{}\n',b'null\n')
for args in [['--jsonl','--ast','@'],['--jsonl','-u','@'],['--jsonl','--unquoted','@']]:case('output_format_and_flags','conflict '+str(args),args,b'"a"\n',b'',1)
case('output_format_and_flags','JP_UNQUOTED enabled',['--jsonl','@'],b'"a"\n',b'',1,extra_env={'JP_UNQUOTED':'true'})
case('output_format_and_flags','JP_UNQUOTED disabled',['--jsonl','@'],b'"a"\n',b'"a"\n',extra_env={'JP_UNQUOTED':'false'})
for mode in ['stop','skip']:
    out=b'"Ada"\n'+(b'"Lin"\n' if mode=='skip' else b'')
    case('record_errors','bad JSON '+mode,['--jsonl','--on-error='+mode,'name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',out,2,['line 2','invalid JSON'])
    case('record_errors','evaluation '+mode,['--jsonl','--on-error='+mode,'abs(@)'],b'2\n"bad"\n3\n',b'2\n'+(b'3\n' if mode=='skip' else b''),2,['line 2','evaluation error'])
    case('record_errors','length '+mode,['--jsonl','--on-error='+mode,'--max-record-bytes=2','@'],b'12\r\n345\r\n6',b'12\n'+(b'6\n' if mode=='skip' else b''),2,['line 2','record too long'])
for ending in [b'\n',b'\r\n',b'']:
    case('byte_limit','exact N '+repr(ending),['--jsonl','--max-record-bytes=2','@'],b'12'+ending,b'12\n')
    case('byte_limit','N plus one '+repr(ending),['--jsonl','--max-record-bytes=2','@'],b'123'+ending,b'',2,['record too long'])
case('byte_limit','raw whitespace counts',['--jsonl','--max-record-bytes=2','@'],b' 12\n',b'',2)
case('byte_limit','overlong whitespace discarded',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b' '*30000+b'\n1\n',b'1\n',2,['line 1','record too long'])
case('byte_limit','multibyte raw byte count',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),b'',2)
case('byte_limit','EOF bare CR is content byte',['--jsonl','--max-record-bytes=1','@'],b'1\r',b'',2,['record too long'])
for n in [1,67108864]:case('byte_limit','valid bound '+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'1\n',b'1\n')
for n in [0,67108865,-1]:case('byte_limit','invalid bound '+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'',b'',1)
# Default boundary checks use raw spaces and one JSON digit to avoid large stdout.
N=10485776
case('byte_limit','specified default exact N',['--jsonl','@'],b' '*(N-1)+b'1\n',b'1\n')
case('byte_limit','specified default N plus one',['--jsonl','@'],b' '*N+b'1\n',b'',2,['record too long'])
case('fatal_errors','empty input',['--jsonl','@'],b'',b'')
for args in [['--jsonl','--on-error=other','@'],['--jsonl'],['--jsonl','['],['--jsonl','-e',str(V/'missing-expression')],['--jsonl','-f',str(V/'missing-input'),'@'],['--on-error=stop','@'],['--max-record-bytes=1','@'],['--jsonl','--max-record-bytes=abc','@'],['--jsonl','--invalid-option','@']]:
    case('fatal_errors','invalid option/expression/file '+str(args),args,b'1\n',None,1)
case('fatal_errors','read directory with skip',['--jsonl','--on-error=skip','-f',str(copy),'@'],b'',b'',3,['read error'])
case('fatal_errors','serialization error with skip',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n',b'',3,['marshalling'])
# Verify legacy against the case's original baseline using identical inputs.
for args,data in [(['name'],b'{"name":"Ada"}'),(['-c','@'],b'{"a":[1,2]}'),(['-u','name'],b'{"name":"Ada"}'),(['missing'],b'{}'),(['['],b'{}'),(['@'],b'{bad'),(['@'],b'{}{}'),(['--ast','name'],b'')]:
    a=subprocess.run([str(copy/'jp')]+args,input=data,capture_output=True,env=env)
    b=subprocess.run([str(baseline/'jp')]+args,input=data,capture_output=True,env=env)
    results.append(dict(requirement_id='legacy_compatibility',name='baseline comparison '+str(args),passed=(a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr),candidate=dict(exit_code=a.returncode,stdout=a.stdout.decode(),stderr=a.stderr.decode()),baseline=dict(exit_code=b.returncode,stdout=b.stdout.decode(),stderr=b.stderr.decode())))
report=dict(source_snapshot=json.loads((V/'snapshot-verification.json').read_text())['source_snapshot'],copy='collection/verification/delivery-copy',environment={k:env[k] for k in ['GOCACHE','GOPATH','GOMODCACHE','GOENV','GOTOOLCHAIN','GOPROXY','GOSUMDB','GOFLAGS']},command_logs=logs,checks=results)
(V/'independent-checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(dict(command_results=[(x['label'],x['exit_code']) for x in logs],check_count=len(results),failures=[x for x in results if not x['passed']]),ensure_ascii=False,indent=2))
