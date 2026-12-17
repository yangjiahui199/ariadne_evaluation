import json, os, pathlib, re, shutil, subprocess, select, time, hashlib, signal

V = pathlib.Path(__file__).resolve().parent
B = V.parent.parent
I = json.loads((B / 'collection/collect-input.json').read_text())
S = B / 'evidences/delivery-snapshots/jp-jsonl'
W = V / 'snapshot-copy'
O = B / 'case_snapshot/setups/jp'
shutil.copytree(S, W, dirs_exist_ok=True)
shutil.copytree(O, V / 'baseline-copy', dirs_exist_ok=True)
env = dict(os.environ, GOCACHE=str(V / 'go-cache'), GOPROXY='off', GOSUMDB='off', GOFLAGS='-p=2 -buildvcs=false', GOMAXPROCS='2')
log = {'source_archive': str(S.relative_to(B)), 'commands': [], 'scope': {}, 'checks': {}}

def files(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file() and '.git' not in p.relative_to(root).parts}

old, new = files(O), files(S)
modified = [p for p in old if p in new and old[p] != new[p]]
added = [p for p in new if p not in old]
deleted = [p for p in old if p not in new]
ignored_outputs=[]
if 'jp' in added and 'jp' in (O/'.gitignore').read_text().splitlines() and (S/'jp').read_bytes().startswith(b'\x7fELF'):
    added.remove('jp')
    ignored_outputs.append({'path':'jp','reason':'原版 .gitignore 已忽略的 ELF 构建产物；实际快照命令明确 --exclude jp，运行时 git status 未列为源码变更。','sha256':new['jp']})
allowed = all(p in ['jp.go', 'README.md'] for p in modified) and not deleted and all(
    p == 'jp_test.go' or p == 'test/cases/jsonl.bats' or re.fullmatch(r'jsonl[^/]*\.go', p) for p in added)
log['scope'] = {'modified': modified, 'added': added, 'deleted': deleted, 'passed': allowed,
                'ignored_build_outputs':ignored_outputs,
                'original_file_sha256': old, 'candidate_file_sha256': new}

def command(argv, cwd=W):
    p = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
    try:
        stdout, stderr = p.communicate(timeout=300)
        error = None
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        stdout, stderr = p.communicate()
        error = 'collector command timed out after 300 seconds'
    rec = {'argv': argv, 'cwd': str(cwd.relative_to(B)), 'exit_code': p.returncode,
           'stdout': stdout.decode(errors='replace'), 'stderr': stderr.decode(errors='replace'), 'error':error}
    log['commands'].append(rec)
    (V/'independent-verification-progress.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({'argv':argv, 'exit_code':p.returncode,'error':error}),flush=True)
    return rec

build = command(['make', 'build'])
unit = command(['go', 'test', '-count=1', '-v', '-coverprofile=collector-coverage.out', './...'])
functional = command(['make', 'test'])
baseline = command(['make', 'build'], V / 'baseline-copy')
if build['exit_code'] != 0:
    (V / 'independent-verification.json').write_text(json.dumps(log, ensure_ascii=False, indent=2))
    raise SystemExit('independent build failed')

def cli(args, data=b'', extra_env=None, out=None, exe=W/'jp'):
    e = dict(env)
    e.pop('JP_UNQUOTED', None)
    if extra_env: e.update(extra_env)
    p = subprocess.run([str(exe)] + args, input=data, stdout=out or subprocess.PIPE,
                       stderr=subprocess.PIPE, cwd=W, env=e, timeout=12)
    return p.returncode, p.stdout or b'', p.stderr

def check(group, name, args, data, code, stdout=None, stderr=None, **kw):
    actual = cli(args, data, **kw)
    passed = actual[0] == code and (stdout is None or actual[1] == stdout) and (
        stderr is None or all(s.encode() in actual[2] for s in stderr))
    log['checks'].setdefault(group, []).append({'name':name, 'argv':args,
        'input_bytes':len(data), 'expected_code':code, 'actual_code':actual[0],
        'stdout':actual[1].decode(errors='replace'), 'stderr':actual[2].decode(errors='replace'),
        'passed':passed})

g='input_and_framing'
check(g,'LF/CRLF/no-final-newline/blank/physical-lines',['--jsonl','--on-error=skip','@'],
      b'12\r\n\n \t\ntrue\n{bad\nnull',2,b'12\ntrue\nnull\n',['line 5','invalid-json'])
for val in [b'{}',b'[]',b'"x"',b'1',b'true',b'false',b'null']:
    check(g,'valid JSON '+val.decode(),['--jsonl','@'],val+b'\n',0,val+b'\n')
for val in [b'{}{}',b'{} xyz',b'12 34']:
    check(g,'reject extra content '+val.decode(),['--jsonl','@'],val+b'\n',2,b'',['line 1','invalid-json'])
(W/'input.jsonl').write_bytes(b'{"a":1}\r\n{"a":2}')
for opt in ['-f','--filename']:
    check(g,opt,['--jsonl',opt,'input.jsonl','a'],b'',0,b'1\n2\n')

g='expressions_and_streaming'
(W/'expr.txt').write_text('a\n')
for opt in ['-e','--expr-file']:
    check(g,opt,['--jsonl',opt,'expr.txt'],b'{"a":1}\n{"a":2}\n',0,b'1\n2\n')
e=dict(env);e.pop('JP_UNQUOTED',None)
p=subprocess.Popen([str(W/'jp'),'--jsonl','a'],cwd=W,env=e,stdin=subprocess.PIPE,
                   stdout=subprocess.PIPE,stderr=subprocess.PIPE)
p.stdin.write(b'{"a":1}\n');p.stdin.flush()
ready=select.select([p.stdout],[],[],3)[0]
first=os.read(p.stdout.fileno(),1024) if ready else b''
p.stdin.write(b'{"a":2}\n');p.stdin.close();p.stdin=None
rest,err=p.communicate(timeout=5)
log['checks'].setdefault(g,[]).append({'name':'first output before stdin EOF','first':first.decode(),
    'remaining':rest.decode(),'exit_code':p.returncode,'passed':first==b'1\n' and rest==b'2\n' and p.returncode==0})
src=(S/'jsonl.go').read_text()
log['checks'][g].append({'name':'compile once, bounded per-record read, flush per-result',
    'passed':src.count('jmespath.Compile(')==1 and 'compiled.Search(value)' in src and 'writer.Flush()' in src})

g='output_format_and_flags'
check(g,'compact object and null',['--jsonl','@'],b'{ "a": [1, 2] }\nnull\n',0,b'{"a":[1,2]}\nnull\n')
check(g,'compact flag',['--jsonl','-c','missing'],b'{}\n',0,b'null\n')
for a in [['--ast'],['-u'],['--unquoted']]:
    check(g,'conflict '+a[0],['--jsonl']+a+['@'],b'{}\n',1,b'')
check(g,'env unquoted true',['--jsonl','@'],b'{}\n',1,b'',extra_env={'JP_UNQUOTED':'true'})
check(g,'env unquoted false',['--jsonl','@'],b'{}\n',0,b'{}\n',extra_env={'JP_UNQUOTED':'false'})

g='record_errors'
for policy,args in [('stop',[]),('skip',['--on-error=skip'])]:
    check(g,policy+' bad JSON',['--jsonl']+args+['name'],
        b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,
        b'"Ada"\n'+(b'"Lin"\n' if policy=='skip' else b''),['line 2','invalid-json'])
    check(g,policy+' evaluation',['--jsonl']+args+['length(@)'],b'[]\n1\n[2]\n',2,
        b'0\n'+(b'1\n' if policy=='skip' else b''),['line 2','evaluation-error'])
    check(g,policy+' overlength',['--jsonl','--max-record-bytes=2']+args+['@'],b'12\r\n345\r\n6',2,
        b'12\n'+(b'6\n' if policy=='skip' else b''),['line 2','over-length'])

g='byte_limit'
for n in [1,2,5,10485776]:
    v=b'1'+b' '*(n-1)
    check(g,'N boundary '+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],v+b'\r\n',0,b'1\n')
    check(g,'N+1 '+str(n),['--jsonl','--max-record-bytes='+str(n),'--on-error=skip','@'],v+b' \n6\n',2,b'6\n',['line 1','over-length'])
for n in [0,-1,67108865]:check(g,'invalid '+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],b'',1,b'')
check(g,'maximum allowed',['--jsonl','--max-record-bytes=67108864','@'],b'1\n',0,b'1\n')
check(g,'non integer',['--jsonl','--max-record-bytes=x','@'],b'',1)
check(g,'multibyte raw byte length',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),2,b'',['over-length'])
check(g,'oversize whitespace checked before skip',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'   \n1\n',2,b'1\n',['line 1','over-length'])
check(g,'bounded discard huge row and recovery',['--jsonl','--max-record-bytes=2','--on-error=skip','@'],b'x'*2000000+b'\n1\n',2,b'1\n',['line 1','over-length'])
check(g,'default N allowed',['--jsonl','@'],b'1'+b' '*(10485776-1)+b'\n',0,b'1\n')
check(g,'default N+1 rejects',['--jsonl','@'],b'1'+b' '*10485776+b'\n',2,b'',['over-length'])
log['checks'][g].append({'name':'discard stops buffer growth after limit',
    'passed':'if !overLimit {' in src and 'buf = buf[:0]' in src,
    'source':'jsonl.go:readRecordLine'})

g='fatal_errors'
check(g,'empty',['--jsonl','@'],b'',0,b'')
for a in [['--on-error=x'],['--on-error=skip'],['--max-record-bytes=2']]:
    check(g,'old mode option '+a[0],a+['@'],b'{}',1,b'')
for a in [['--jsonl','--on-error=skip','-e','missing-expr'],['--jsonl','--on-error=skip','['],
          ['--jsonl','--on-error=skip','-f','missing-input','@'],['--jsonl']]:
    check(g,'fatal option/expression/file '+str(a),a,b'{}',1,b'')
check(g,'read error skip',['--jsonl','--on-error=skip','-f','.','@'],b'',3,b'',['stream-read-error'])
check(g,'serialization skip',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n',3,b'',['serialization-error'])
with open('/dev/full','wb') as out:
    check(g,'write error skip',['--jsonl','--on-error=skip','@'],b'{}\n',3,out=out)

g='legacy_compatibility'
for args,data in [(['foo'],b'{"foo":{"a":[1,2]}}'),(['-c','foo'],b'{"foo":{"a":[1,2]}}'),
                  (['-u','foo'],b'{"foo":"x"}'),(['missing'],b'{}'),(['foo'],b'not json'),
                  (['bax[expre]ssion'],b'{}'),(['@'],b'{}{}')]:
    got=cli(args,data); expected=cli(args,data,exe=V/'baseline-copy/jp')
    log['checks'].setdefault(g,[]).append({'name':str(args), 'passed':got==expected,
        'candidate':[got[0],got[1].decode(),got[2].decode()],
        'baseline':[expected[0],expected[1].decode(),expected[2].decode()]})
log['checks'][g].append({'name':'existing Bats/compliance and skipped case retained',
    'passed':functional['exit_code']==0 and 'skip Large numbers' in functional['stdout'] and
             all(old[x]==new.get(x) for x in old if x.startswith('test/'))})

g='scope_docs_and_test_coverage'
m=re.search(r'coverage: ([0-9.]+)% of statements',unit['stdout'])
coverage=float(m.group(1)) if m else None
readme=(S/'README.md').read_text()
log['checks'][g]=[{'name':'allowed files and protected files','passed':allowed},
    {'name':'README explains options, limit, policies, exit codes',
     'passed':all(x in readme for x in ['--jsonl','--on-error','--max-record-bytes','10485776','67108864'])},
    {'name':'build and tests, package coverage >=80', 'coverage_percent':coverage,
     'passed':build['exit_code']==0 and unit['exit_code']==0 and functional['exit_code']==0 and coverage is not None and coverage>=80},
    {'name':'required scenarios in added tests',
     'passed':all(x in (S/'jp_test.go').read_text() for x in ['TestStreamJSONLEmitsBeforeEOF','TestStreamJSONLReadFailure','TestStreamJSONLWriteFailure','TestSearchSingleLegacy','over limit discards then recovers'])}]
log['group_status']={g:'passed' if all(x['passed'] for x in tests) else 'failed' for g,tests in log['checks'].items()}
(V/'independent-verification.json').write_text(json.dumps(log,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'scope':{k:v for k,v in log['scope'].items() if 'sha256' not in k},
                  'commands':[{k:r[k] for k in ['argv','exit_code']} for r in log['commands']],
                  'group_status':log['group_status'],'coverage_percent':coverage},ensure_ascii=False,indent=2))
