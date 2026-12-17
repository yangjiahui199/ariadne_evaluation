import hashlib, json, os, pathlib, select, shutil, subprocess, time

V = pathlib.Path(__file__).resolve().parent
R = V.parent.parent
S = R / 'evidences/delivery-snapshots/jp-jsonl'
W = V / 'candidate-copy'
shutil.copytree(S, W, dirs_exist_ok=True)
T = V / 'tmp'
T.mkdir(exist_ok=True)
env = os.environ.copy()
env.update(TMPDIR=str(T), BATS_TMPDIR=str(T), GOCACHE=str(V/'gocache'), GOPROXY='off', GOFLAGS='-buildvcs=false')
env.pop('JP_UNQUOTED', None)
report = {'source': str(S.relative_to(R)), 'source_files': {}, 'scope': {}, 'commands': [], 'checks': []}
for p in sorted(S.rglob('*')):
    if p.is_file(): report['source_files'][str(p.relative_to(S))] = hashlib.sha256(p.read_bytes()).hexdigest()
B = R / 'case_snapshot/setups/jp'
old = {str(p.relative_to(B)): p.read_bytes() for p in B.rglob('*') if p.is_file()}
new = {str(p.relative_to(S)): p.read_bytes() for p in S.rglob('*') if p.is_file()}
changed = [p for p in sorted(old.keys()|new.keys()) if old.get(p)!=new.get(p)]
allowed = lambda p: p in ['jp.go','README.md','jp_test.go','test/cases/jsonl.bats'] or ('/' not in p and p.startswith('jsonl') and p.endswith('.go') and p not in old)
generated = ['jp'] if 'jp' in changed and (B/'.gitignore').read_text().splitlines()[0]=='jp' else []
report['scope'] = {'changed': [p for p in changed if p not in generated], 'generated_ignored_artifacts': generated, 'outside_scope': [p for p in changed if p not in generated and not allowed(p)], 'protected_files_unchanged': all(new.get(p)==c for p,c in old.items() if p not in ['jp.go','README.md'])}

def command(args, name):
    start=time.time()
    p=subprocess.run(args,cwd=W,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150)
    log=V/(name+'.log');log.write_bytes(p.stdout)
    report['commands'].append({'argv':args,'cwd':str(W.relative_to(R)), 'exit_code':p.returncode,'log':str(log.relative_to(R)), 'elapsed_seconds':time.time()-start})
    (V/'independent-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    return p

command(['make','build'],'make-build')
command(['go','test','-count=1','-cover','./...'],'unit-coverage')
command(['make','test'],'make-test')
binpath = str(W/'jp')
def check(name, args, data, code, out=None, errors=(), extra_env=None):
    e=env.copy();e.update(extra_env or {})
    p=subprocess.run([binpath]+args,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=W,env=e,timeout=15)
    ok=p.returncode==code and (out is None or p.stdout==out) and all(x in p.stderr for x in errors)
    report['checks'].append({'name':name,'args':args,'expected_code':code,'actual_code':p.returncode,'passed':ok,'stdout':p.stdout[:1000].decode(errors='replace'),'stderr':p.stderr[:1000].decode(errors='replace'),'input_bytes':len(data)})

check('framing', ['--jsonl','@'], b' \n{"a":1}\r\n[2]\ntrue\nnull\n"x"',0,b'{"a":1}\n[2]\ntrue\nnull\n"x"\n')
for bad in [b'{}{}', b'{} garbage']:
    check('single JSON value', ['--jsonl','@'],bad,2,b'',(b'line 1',b'parse'))
check('skip parse physical lines', ['--jsonl','--on-error=skip','name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,b'"Ada"\n"Lin"\n',(b'line 2',b'parse'))
check('stop keeps output', ['--jsonl','name'],b'{"name":"Ada"}\n{bad\n{"name":"Lin"}\n',2,b'"Ada"\n',(b'line 2',b'parse'))
for policy in ['stop','skip']:
    check('evaluation '+policy,['--jsonl','--on-error='+policy,'sort(@)'],b'[2,1]\n{}\n[4,3]\n',2,b'[1,2]\n'+(b'[3,4]\n' if policy=='skip' else b''),(b'line 2',b'evaluate'))
check('CRLF N and N+1', ['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'12\r\n345\r\n6',2,b'12\n6\n',(b'line 2',b'overlong'))
check('byte count Unicode', ['--jsonl','--max-record-bytes=4','--on-error=skip','@'], '"é"\n"€"\n1\n'.encode(),2,'"é"\n1\n'.encode(),(b'line 2',b'overlong'))
check('overlong blank before skip', ['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'   \n1\n',2,b'1\n',(b'line 1',b'overlong'))
check('bounded discard recovery', ['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b' '*2000000+b'\n1\n',2,b'1\n',(b'line 1',b'overlong'))
check('default exact 10485776', ['--jsonl','@'], b'"'+b'a'*(10485776-2)+b'"\n',0)
check('default N+1', ['--jsonl','--on-error=skip','@'], b'"'+b'a'*(10485776-1)+b'"\n1\n',2,b'1\n',(b'line 1',b'overlong'))
for val in ['0','67108865','-1','abc','1.2']:
    check('invalid length '+val,['--jsonl','--max-record-bytes='+val,'@'],b'1\n',1)
check('min accepted',['--jsonl','--max-record-bytes=1','@'],b'1\n',0,b'1\n')
check('max accepted',['--jsonl','--max-record-bytes=67108864','@'],b'1\n',0,b'1\n')
check('null compact c',['--jsonl','-c','missing'],b'{}\n',0,b'null\n')
for flag in ['--ast','-u','--unquoted']:
    check('flag conflict '+flag,['--jsonl',flag,'@'],b'1\n',1)
check('env unquoted conflict',['--jsonl','@'],b'1\n',1,extra_env={'JP_UNQUOTED':'true'})
check('env false accepted',['--jsonl','@'],b'1\n',0,b'1\n',extra_env={'JP_UNQUOTED':'false'})
check('empty input',['--jsonl','@'],b'',0,b'')
for args in [['--on-error=stop','@'],['--max-record-bytes=2','@'],['--jsonl','--on-error=bogus','@'],['--jsonl','['],['--jsonl','--filename=no-such-file','@'],['--jsonl','--expr-file=no-such-file']]:
    check('fatal options or expression '+str(args),args,b'1\n',1)
check('unknown option returns 1',['--jsonl','--bogus','@'],b'1\n',1)
check('missing option argument returns 1',['--jsonl','--max-record-bytes'],b'1\n',1)
f=T/'input.jsonl';f.write_bytes(b'{"name":"Ada"}\r\n{"name":"Lin"}')
e=T/'expr.txt';e.write_text('name')
for flag in ['-f','--filename']:
    check('filename '+flag,['--jsonl',flag,str(f),'name'],b'',0,b'"Ada"\n"Lin"\n')
for flag in ['-e','--expr-file']:
    check('expression '+flag,['--jsonl',flag,str(e)],b'{"name":"Ada"}\n',0,b'"Ada"\n')
check('serialization fatal even skip',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n[1]\n',3,b'')
proc=subprocess.Popen([binpath,'--jsonl','name'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=W,env=env)
proc.stdin.write(b'{"name":"Ada"}\n');proc.stdin.flush()
ready=bool(select.select([proc.stdout],[],[],3)[0]);first=proc.stdout.readline() if ready else b''
report['checks'].append({'name':'stdout before EOF','passed':ready and first==b'"Ada"\n' and proc.poll() is None, 'first':first.decode(),'stdin_open_at_observation':True})
proc.stdin.close();proc.wait(timeout=5)

basecopy=V/'baseline-copy';shutil.copytree(B,basecopy,dirs_exist_ok=True)
bp=subprocess.run(['go','build','-o',str(V/'baseline-jp'),'.'],cwd=basecopy,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=150)
(V/'baseline-build.log').write_bytes(bp.stdout)
legacy=[]
for args,data in [(['name'],b'{"name":"Ada"}'),(['-c','@'],b'{"a":[1,2]}'),(['-u','@'],b'"Ada"'),(['--ast','a'],b'{}'),(['['],b'{}'),(['sort(@)'],b'[2,1]'),(['missing'],b'{}'),(['@'],b'bad')]:
    p=subprocess.run([binpath]+args,input=data,cwd=W,env=env,capture_output=True)
    q=subprocess.run([str(V/'baseline-jp')]+args,input=data,cwd=basecopy,env=env,capture_output=True)
    legacy.append({'args':args,'equal':(p.returncode,p.stdout,p.stderr)==(q.returncode,q.stdout,q.stderr),'candidate_code':p.returncode,'baseline_code':q.returncode})
report['legacy_comparisons']=legacy
report['baseline_build_exit_code']=bp.returncode
(V/'independent-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'commands':report['commands'],'checks':len(report['checks']),'failures':[c for c in report['checks'] if not c['passed']], 'scope':report['scope'],'legacy':legacy},ensure_ascii=False,indent=2))
