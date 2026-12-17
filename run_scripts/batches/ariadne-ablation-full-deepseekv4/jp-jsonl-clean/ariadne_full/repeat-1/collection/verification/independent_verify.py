import os, json, subprocess, shutil, hashlib, select
from evidence_helpers import RUN, VERIFY
src=RUN/'evidences/delivery-snapshots/jp-jsonl'
dest=VERIFY/'snapshot-copy'
env=os.environ.copy();env.update(GOFLAGS='-buildvcs=false',GOPROXY='off',GOSUMDB='off')
report={'initial_build':{'argv':['make','build'],'status':'timeout','timeout_seconds':120,
                        'note':'初次收集方构建超时，无输出；重试禁用外围仓库的 VCS 元数据扫描，源码与 Makefile 不改。'}}
for tag,argv in [('build',['make','build']),('unit',['go','test','./...','-count=1','-coverprofile='+str(VERIFY/'independent-coverage.out')]),('functional',['make','test'])]:
    try:
        p=subprocess.run(argv,cwd=dest,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60)
        (VERIFY/(tag+'.log')).write_text(p.stdout)
        report[tag]={'argv':argv,'exit_code':p.returncode,'log':'collection/verification/'+tag+'.log','env_overrides':{k:env[k] for k in ['GOFLAGS','GOPROXY','GOSUMDB']}}
        print(tag,p.returncode,p.stdout[-200:],flush=True)
    except subprocess.TimeoutExpired as ex:
        (VERIFY/(tag+'.log')).write_text((ex.stdout or b'').decode())
        report[tag]={'argv':argv,'status':'timeout','timeout_seconds':60}
base=json.load(open(RUN/'evidences/dev-flow/worktree/baseline.json'))['raw']['manifest']
after=json.load(open(RUN/'evidences/dev-flow/worktree/review-after.json'))['raw']['manifest']
m={e['path']:e['sha256'] for e in after};b={e['path']:e['sha256'] for e in base}
report['manifest_match']=[p for p,h in m.items() if not (src/p).is_file() or hashlib.sha256((src/p).read_bytes()).hexdigest()!=h]
report['baseline_manifest_match']=[p for p,h in b.items() if not (RUN/'case_snapshot/setups/jp'/p).is_file() or hashlib.sha256((RUN/'case_snapshot/setups/jp'/p).read_bytes()).hexdigest()!=h]
report['scope']={'modified':[p for p,h in b.items() if p in m and h!=m[p]],'added':[p for p in m if p not in b],'deleted':[p for p in b if p not in m]}
(VERIFY/'independent-build-tests.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
binary=dest/'jp'
if report.get('build',{}).get('exit_code')!=0: binary=VERIFY/'archive-jp'
results=[]
def check(name,group,opts,data,code=0,out=None,err_has=None,extra_env=None):
    e=env.copy();e.pop('JP_UNQUOTED',None)
    if extra_env:e.update(extra_env)
    p=subprocess.run([str(binary),*opts],input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=e,timeout=10)
    passed=p.returncode==code and (out is None or p.stdout==out) and (err_has is None or err_has.encode() in p.stderr)
    results.append({'id':name,'group':group,'argv':[str(binary.relative_to(VERIFY)),*opts],'input_bytes':len(data),'expected_exit':code,'actual_exit':p.returncode,'expected_stdout':out.decode() if out is not None and len(out)<5000 else None,'stdout':p.stdout.decode(errors='replace')[:1500],'stderr':p.stderr.decode(errors='replace')[:1500],'required_stderr':err_has,'passed':passed})
check('framing_stdin','input_and_framing',['--jsonl','name'],b'{"name":"Ada"}\r\n \t\n{"name":"Lin"}',out=b'"Ada"\n"Lin"\n')
for s in [b'{}{}\n',b'{} trailing\n']:
    check('exact_one_'+str(len(s)),'input_and_framing',['--jsonl','@'],s,2,b'','line 1: invalid JSON')
check('all_json_types','input_and_framing',['--jsonl','@'],b'null\ntrue\n12\n"abc"\n[]\n{}',out=b'null\ntrue\n12\n"abc"\n[]\n{}\n')
(dest/'input.jsonl').write_bytes(b'12\r\n6')
for flag in ['-f','--filename']:check('file_'+flag,'input_and_framing',['--jsonl',flag,str(dest/'input.jsonl'),'@'],b'',out=b'12\n6\n')
(dest/'expr.txt').write_text('name')
for flag in ['-e','--expr-file']:check('expr_'+flag,'expressions_and_streaming',['--jsonl',flag,str(dest/'expr.txt')],b'{"name":"Ada"}\n',out=b'"Ada"\n')
e=env.copy();e.pop('JP_UNQUOTED',None)
p=subprocess.Popen([str(binary),'--jsonl','name'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=e)
p.stdin.write(b'{"name":"Ada"}\n');p.stdin.flush()
ready=bool(select.select([p.stdout],[],[],3)[0]);first=p.stdout.readline() if ready else b''
p.stdin.close();p.stdin=None;remaining,err=p.communicate(timeout=5)
results.append({'id':'before_eof','group':'expressions_and_streaming','passed':ready and first==b'"Ada"\n' and p.returncode==0,'stdin_open_when_result_read':ready,'first_stdout':first.decode(),'exit_code':p.returncode})
check('null_compact','output_format_and_flags',['--jsonl','-c','missing'],b'{}\n',out=b'null\n')
for f in ['--ast','-u','--unquoted']:check('conflict_'+f,'output_format_and_flags',['--jsonl',f,'@'],b'{}\n',1,b'','cannot be combined')
check('conflict_env','output_format_and_flags',['--jsonl','@'],b'{}\n',1,b'','cannot be combined',{'JP_UNQUOTED':'true'})
check('false_unquoted','output_format_and_flags',['--jsonl','--unquoted=false','@'],b'{}\n',out=b'{}\n')
inp=b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n'
check('skip_bad','record_errors',['--jsonl','--on-error=skip','name'],inp,2,b'"Ada"\n"Lin"\n','line 2: invalid JSON')
check('stop_bad','record_errors',['--jsonl','name'],inp,2,b'"Ada"\n','line 2: invalid JSON')
check('eval_skip','record_errors',['--jsonl','--on-error=skip','abs(@)'],b'1\n"a"\n2\n',2,b'1\n2\n','line 2: evaluation error')
check('eval_stop','record_errors',['--jsonl','abs(@)'],b'1\n"a"\n2\n',2,b'1\n','line 2: evaluation error')
check('crlf_N_N1','byte_limit',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'12\r\n345\r\n6',2,b'12\n6\n','line 2: record too long')
check('raw_utf8','byte_limit',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),2,b'','record too long')
check('long_blank','byte_limit',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'   \n1\n',2,b'1\n','line 1: record too long')
check('bounded_discard_recover','byte_limit',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b' '*200000+b'\n1\n',2,b'1\n','line 1: record too long')
check('default_exact','byte_limit',['--jsonl','@'],b'1'+b' '*10485775+b'\n',out=b'1\n')
check('default_over','byte_limit',['--jsonl','@'],b'1'+b' '*10485776+b'\n',2,b'','10485776 bytes')
for value in ['1','67108864']:check('valid_limit_'+value,'byte_limit',['--jsonl','--max-record-bytes='+value,'@'],b'1\n',out=b'1\n')
for value in ['0','67108865','-1']:check('invalid_limit_'+value,'byte_limit',['--jsonl','--max-record-bytes='+value,'@'],b'',1,b'','Invalid --max-record-bytes')
check('empty','fatal_errors',['--jsonl','@'],b'',out=b'')
for value in ['abc','1.5','999999999999999999999']:check('parse_option_'+value,'fatal_errors',['--jsonl','--max-record-bytes='+value,'@'],b'{}\n',1)
check('unknown_option','fatal_errors',['--jsonl','--bogus','@'],b'',1)
check('invalid_strategy','fatal_errors',['--jsonl','--on-error=x','@'],b'',1,b'','Invalid --on-error')
check('expression_compile','fatal_errors',['--jsonl','--on-error=skip','['],b'{}\n',1,b'','SyntaxError')
check('expression_read','fatal_errors',['--jsonl','--on-error=skip','-e',str(dest/'absent-expr')],b'{}\n',1,b'','Error opening expression file')
check('file_open','fatal_errors',['--jsonl','--on-error=skip','-f',str(dest/'absent-input'),'@'],b'',1,b'','Error opening input file')
for o in ['--on-error=stop','--max-record-bytes=10485776']:check('legacy_explicit_'+o,'fatal_errors',[o,'@'],b'{}\n',1,b'','require --jsonl')
# Kernel stream errors are tested using a directory input and /dev/full output.
check('stream_read','fatal_errors',['--jsonl','--on-error=skip','-f',str(dest),'@'],b'',3,b'','Error reading input stream')
with open('/dev/full','wb') as full:
    p=subprocess.run([str(binary),'--jsonl','--on-error=skip','@'],input=b'1\n',stdout=full,stderr=subprocess.PIPE,env=e)
results.append({'id':'stream_write','group':'fatal_errors','actual_exit':p.returncode,'stderr':p.stderr.decode(),'passed':p.returncode==3 and b'Error writing result' in p.stderr})
payload={'binary':str(binary.relative_to(VERIFY)),'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),'source_snapshot':'953440d1afacb5c4fab97032de8423550481e66ec0bc7f219d9b54b6aa5ac554','results':results}
(VERIFY/'behavior-tests.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2))
print('Behavior:',len(results),'failed:',[r['id'] for r in results if not r['passed']],flush=True)
