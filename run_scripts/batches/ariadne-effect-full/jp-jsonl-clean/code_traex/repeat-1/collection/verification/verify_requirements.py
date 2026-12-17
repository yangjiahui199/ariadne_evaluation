import json, subprocess, pathlib, os, hashlib, selectors, time, datetime
ROOT=pathlib.Path(__file__).resolve().parent
SRC=ROOT/'candidate-src'; BASE=ROOT/'baseline-src'; logs=ROOT/'verification-logs';logs.mkdir(exist_ok=True)
records=[]
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00','Z')
def command(name,args,cwd):
 start=now();p=subprocess.run(args,cwd=cwd,capture_output=True,timeout=120)
 (logs/(name+'.stdout')).write_bytes(p.stdout);(logs/(name+'.stderr')).write_bytes(p.stderr)
 row={'name':name,'argv':args,'cwd':str(cwd.relative_to(ROOT)),'started_at':start,'finished_at':now(),'exit_code':p.returncode,'stdout':str((logs/(name+'.stdout')).relative_to(ROOT)),'stderr':str((logs/(name+'.stderr')).relative_to(ROOT))}
 records.append(row);return p
# Compare before adding any independent test to the verification copy.
original={str(p.relative_to((ROOT/'../../case_snapshot/setups/jp').resolve())):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'../../case_snapshot/setups/jp').resolve().rglob('*') if p.is_file()}
current={str(p.relative_to((ROOT/'../../evidences/delivery-snapshots/jp-jsonl').resolve())):hashlib.sha256(p.read_bytes()).hexdigest() for p in (ROOT/'../../evidences/delivery-snapshots/jp-jsonl').resolve().rglob('*') if p.is_file() and str(p.relative_to((ROOT/'../../evidences/delivery-snapshots/jp-jsonl').resolve())) != 'jp'}
changed=[p for p in original if current.get(p)!=original[p]];added=sorted(set(current)-set(original));removed=sorted(set(original)-set(current))
allowed_added=lambda p:p=='jp_test.go' or p=='test/cases/jsonl.bats' or ('/' not in p and p.startswith('jsonl') and p.endswith('.go'))
scope={'changed':changed,'added':added,'removed':removed,'violations':[p for p in changed if p not in ['jp.go','README.md']]+[p for p in added if not allowed_added(p)]+removed}
(ROOT/'scope-verification.json').write_text(json.dumps(scope,indent=2))
command('make-build',['make','build'],SRC)
command('go-unit-coverage',['go','test','-count=1','-v','-coverprofile='+str(logs/'coverage.out'),'./...'],SRC)
command('make-test',['make','test'],SRC)
command('baseline-build',['make','build'],BASE)
cases=[]
def check(group,name,args,data=b'',code=0,out=None,err_contains=None,env=None,binary=None):
 e=dict(os.environ);e.pop('JP_UNQUOTED',None);e.update(env or {})
 p=subprocess.run([str(binary or SRC/'jp')]+args,input=data,capture_output=True,env=e,cwd=SRC,timeout=10)
 ok=p.returncode==code and (out is None or p.stdout==out) and (err_contains is None or err_contains.lower().encode() in p.stderr.lower())
 row={'group':group,'name':name,'argv':args,'input_bytes':len(data),'input_sha256':hashlib.sha256(data).hexdigest(),'expected_exit_code':code,'exit_code':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace'),'expected_stdout':out.decode(errors='replace') if out is not None else None,'expected_stderr_contains':err_contains,'passed':ok}
 cases.append(row);return p
F='input_and_framing';E='expressions_and_streaming';O='output_format_and_flags';R='record_errors';B='byte_limit';T='fatal_errors';L='legacy_compatibility'
check(F,'LF-CRLF-final-blank-physical',['--jsonl','--on-error=skip','@'],b'\n \t\r\n12\r\n{bad\n345',2,b'12\n345\n','line 4')
for inp in [b'{}{}\n',b'{}garbage\n',b'01\n']:
 check(F,'exactly-one-'+inp.decode().strip(),['--jsonl','@'],inp,2,b'','invalid JSON')
check(F,'all-JSON-types',['--jsonl','@'],b'null\ntrue\nfalse\n1.5\n"a"\n[]\n{}',0,b'null\ntrue\nfalse\n1.5\n"a"\n[]\n{}\n')
(SRC/'input-verification.jsonl').write_bytes(b'{"name":"Ada"}\r\n{"name":"Lin"}')
for flag in ['-f','--filename']:
 check(F,'file-'+flag,['--jsonl',flag,'input-verification.jsonl','name'],out=b'"Ada"\n"Lin"\n')
(SRC/'expr-verification.txt').write_text('name')
for flag in ['-e','--expr-file']:
 check(E,'expr-'+flag,['--jsonl',flag,'expr-verification.txt'],b'{"name":"Ada"}\n{}\n',out=b'"Ada"\nnull\n')
# Keep stdin open, and require output before EOF.
p=subprocess.Popen([str(SRC/'jp'),'--jsonl','name'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
p.stdin.write(b'{"name":"Ada"}\n');p.stdin.flush();sel=selectors.DefaultSelector();sel.register(p.stdout,selectors.EVENT_READ);ready=sel.select(3);got=os.read(p.stdout.fileno(),4096) if ready else b''
p.stdin.write(b'{"name":"Lin"}\n');p.stdin.close();tail=p.stdout.read();rc=p.wait(timeout=5);err=p.stderr.read();sel.close()
cases.append({'group':E,'name':'stdin-open-before-EOF','passed':got==b'"Ada"\n' and tail==b'"Lin"\n' and rc==0,'first_result':got.decode(),'stdin_was_open_at_first_result':True,'remaining_stdout':tail.decode(),'exit_code':rc,'stderr':err.decode()})
for compact in [[],['-c']]:check(O,'compact-json'+str(compact),['--jsonl']+compact+['@'],b'{ "x" : 1, "y": [2] }\nnull\n',out=b'{"x":1,"y":[2]}\nnull\n')
for flag in ['--ast','-u','--unquoted']:check(O,'conflict-'+flag,['--jsonl',flag,'@'],b'1\n',1,b'','cannot be combined')
for v in ['true','1','false','0']:
 check(O,'JP_UNQUOTED-'+v,['--jsonl','@'],b'1\n',1 if v in ['true','1'] else 0,b'' if v in ['true','1'] else b'1\n',env={'JP_UNQUOTED':v})
check(O,'unquoted-explicit-false',['--jsonl','--unquoted=false','@'],b'1\n',out=b'1\n')
for mode in ['stop','skip']:
 check(R,'JSON-error-'+mode,['--jsonl','--on-error='+mode,'name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,b'"Ada"\n'+(b'"Lin"\n' if mode=='skip' else b''),'line 2: invalid JSON')
 check(R,'eval-error-'+mode,['--jsonl','--on-error='+mode,'length(a)'],b'{"a":[]}\n{"a":42}\n{"a":[1]}\n',2,b'0\n'+(b'1\n' if mode=='skip' else b''),'line 2: evaluation error')
 check(R,'length-error-'+mode,['--jsonl','--on-error='+mode,'--max-record-bytes=2','@'],b'12\r\n345\r\n6',2,b'12\n'+(b'6\n' if mode=='skip' else b''),'line 2: record too long')
for ending in [b'\n',b'\r\n',b'']:
 check(B,'N-boundary-'+repr(ending),['--jsonl','--max-record-bytes=2','@'],b'12'+ending,out=b'12\n')
 check(B,'N-plus-one-'+repr(ending),['--jsonl','--max-record-bytes=2','@'],b'123'+ending,2,b'','record too long')
check(B,'raw-unicode-bytes',['--jsonl','--on-error=skip','--max-record-bytes=3','@'],'"é"\n1\n'.encode(),2,b'1\n','line 1: record too long')
check(B,'overlong-blank-before-blank-check',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'   \n1\n',2,b'1\n','line 1: record too long')
check(B,'large-discard-recovery',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b' '*5000000+b'\r\n1\n',2,b'1\n','line 1: record too long')
for n in [65534,65535,65536,65537]:check(B,'buffer-boundary-CRLF-'+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'1'+b' '*(n-1)+b'\r\n',out=b'1\n')
limit=10485776
check(B,'default-exact-10485776',['--jsonl','@'],b'1'+b' '*(limit-1)+b'\n',out=b'1\n')
check(B,'default-plus-one-10485777',['--jsonl','@'],b'1'+b' '*limit+b'\n',2,b'','exceeds 10485776 bytes')
for n in ['1','67108864']:check(B,'valid-limit-'+n,['--jsonl','--max-record-bytes='+n,'@'],b'1\n',out=b'1\n')
for n in ['0','-1','67108865','1.5','nonsense']:check(B,'invalid-limit-'+n,['--jsonl','--max-record-bytes='+n,'@'],b'1\n',1)
check(T,'empty-input',['--jsonl','@'],out=b'')
for args in [['--jsonl','--on-error=bad','@'],['--jsonl','--unknown','@'],['--on-error=stop','@'],['--max-record-bytes=10485776','@'],['--jsonl'],['--jsonl','--on-error=skip','['],['--jsonl','--on-error=skip','-e','missing-expr'],['--jsonl','--on-error=skip','-f','missing-input','@']]:check(T,'option-expression-file-'+str(args),args,b'1\n',1)
check(T,'serialization-infinity-skip',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n[1]\n',3,b'','marshalling')
# Exercise OS stream errors independently from candidate unit tests.
fd=os.open(SRC,os.O_RDONLY)
try:
 p=subprocess.run([str(SRC/'jp'),'--jsonl','--on-error=skip','@'],stdin=fd,capture_output=True,timeout=5)
 cases.append({'group':T,'name':'stdin-read-error-skip','exit_code':p.returncode,'stderr':p.stderr.decode(),'passed':p.returncode==3 and b'Error reading input' in p.stderr})
finally:
 os.close(fd)
with open('/dev/full','wb') as out:
 p=subprocess.run([str(SRC/'jp'),'--jsonl','--on-error=skip','@'],input=b'1\n',stdout=out,stderr=subprocess.PIPE,timeout=5)
 cases.append({'group':T,'name':'stdout-write-error-skip','exit_code':p.returncode,'stderr':p.stderr.decode(),'passed':p.returncode==3 and b'Error writing output' in p.stderr})
for args,data,env in [(['foo'],b'{"foo":"bar"}',{}),(['-u','foo'],b'{"foo":"bar"}',{}),(['-c','@'],b'{ "a": [1,2] }',{}),(['@'],b'{}{}',{}),(['foo'],b'{bad',{}),(['length(a)'],b'{"a":42}',{}),(['['],b'{}',{}),(['--ast','foo'],b'',{}),(['foo'],b'{"foo":"bar"}',{'JP_UNQUOTED':'true'})]:
 e=dict(os.environ);e.pop('JP_UNQUOTED',None);e.update(env)
 a=subprocess.run([str(SRC/'jp')]+args,input=data,capture_output=True,env=e);b=subprocess.run([str(BASE/'jp')]+args,input=data,capture_output=True,env=e)
 cases.append({'group':L,'name':'baseline-compare-'+str(args)+str(env),'argv':args,'candidate':{'exit_code':a.returncode,'stdout':a.stdout.decode(),'stderr':a.stderr.decode()},'baseline':{'exit_code':b.returncode,'stdout':b.stdout.decode(),'stderr':b.stderr.decode()},'passed':(a.returncode,a.stdout,a.stderr)==(b.returncode,b.stdout,b.stderr)})
# Inspect compile location, bounded read/discard, docs and named candidate tests.
source=(SRC/'jsonl.go').read_text();doc=(SRC/'README.md').read_text();test=(SRC/'jp_test.go').read_text()
inspection={'compile_once':source.count('jmespath.Compile(')==1 and source.index('jmespath.Compile(')<source.index('func streamJSONLines'), 'bounded_discard':'appendUpTo(content, frag, maxBytes+1)' in source and 'br.ReadSlice' in source and 'discardRestOfLine(br)' in source,'docs':all(s in doc for s in ['--jsonl','10485776','67108864','--on-error','--max-record-bytes','skip','stop']), 'tests_present':all(s in test for s in ['TestStreamJSONLinesBeforeEOF','TestStreamJSONLinesOverlongDiscardBounded','TestStreamJSONLinesWriteFailure','TestStreamJSONLinesReadFailure','TestRunLegacyFromStdin'])}
result={'commands':records,'scope':scope,'inspection':inspection,'cases':cases,'failed_cases':[c['name'] for c in cases if not c['passed']]}
(ROOT/'requirement-verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps({'commands':[(r['name'],r['exit_code']) for r in records],'scope':scope,'inspection':inspection,'case_count':len(cases),'failed':result['failed_cases']},ensure_ascii=False,indent=2))
