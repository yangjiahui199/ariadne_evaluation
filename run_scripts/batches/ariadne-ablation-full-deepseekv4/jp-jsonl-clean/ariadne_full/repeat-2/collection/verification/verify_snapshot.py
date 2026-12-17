import json, subprocess, pathlib, os, hashlib, select, time
from datetime import datetime, timezone
from evidence_lib import HERE, RUN

root=HERE/'snapshot'
results=[]
# Avoid walking the enclosing benchmark repository for VCS stamping.
os.environ['GOFLAGS']='-buildvcs=false'
def now(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def command(label, argv, **kwargs):
    start=now()
    p=subprocess.run(argv,cwd=root,capture_output=True,timeout=90,**kwargs)
    record=dict(label=label,argv=argv,started_at=start,finished_at=now(),exit_code=p.returncode,
                stdout=p.stdout.decode(errors='replace'),stderr=p.stderr.decode(errors='replace'),GOFLAGS=os.environ['GOFLAGS'])
    results.append(record)
    json.dump(dict(snapshot='evidences/delivery-snapshots/jp-jsonl',origin='collector',results=results),open(HERE/'independent-verification.json','w'),ensure_ascii=False,indent=2)
    print(label,p.returncode,record['stdout'][-250:],record['stderr'][-250:],flush=True)
    return p

command('unit_test_and_coverage',['go','test','-count=1','-coverprofile=../independent-coverage.out','./...'])
command('make_build',['make','build'])
command('make_test',['make','test'])

def case(label,flags,data,code,out=None,err_contains=None,env=None):
    p=command(label,['./jp']+flags,input=data,env=env)
    ok=p.returncode==code and (out is None or p.stdout==out) and (err_contains is None or err_contains.encode() in p.stderr)
    results[-1]['expectation']=dict(exit_code=code,stdout=out.decode() if out is not None else None,stderr_contains=err_contains)
    results[-1]['passed']=ok

case('framing_and_line_numbers',['--jsonl','--on-error=skip','@'],b' \t\r\n12\n{}{}\r\ntrue\nnull',2,b'12\ntrue\nnull\n','line 3: invalid-json')
case('trailing_garbage',['--jsonl','@'],b'{}xyz\n',2,b'','invalid-json')
case('stop_preserves_output',['--jsonl','name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,b'"Ada"\n','line 2: invalid-json')
case('skip_recovers',['--jsonl','--on-error=skip','name'],b'{"name":"Ada"}\n{bad\n\n{"name":"Lin"}\n',2,b'"Ada"\n"Lin"\n','line 2: invalid-json')
case('eval_stop',['--jsonl','length(@)'],b'[]\n12\n{}\n',2,b'0\n','line 2: eval-error')
case('eval_skip',['--jsonl','--on-error=skip','length(@)'],b'[]\n12\n{}\n',2,b'0\n0\n','line 2: eval-error')
case('compact_and_null',['--jsonl','-c','missing'],b'{}\n',0,b'null\n')
case('empty',['--jsonl','@'],b'',0,b'')
for flags in [['--jsonl','--ast','@'],['--jsonl','-u','@'],['--on-error=skip','@'],['--max-record-bytes=2','@'],['--jsonl','--on-error=bad','@'],['--jsonl','--max-record-bytes=0','@'],['--jsonl','--max-record-bytes=67108865','@'],['--jsonl','--max-record-bytes=foo','@'],['--jsonl','['],['--jsonl','-f','nonexistent-input','@'],['--jsonl','-e','nonexistent-expression']]:
    case('invalid_'+str(len(results)),flags,b'{}\n',1,b'')
env=dict(os.environ,JP_UNQUOTED='true')
case('unquoted_env_conflict',['--jsonl','@'],b'{}\n',1,b'',env=env)
case('unquoted_false_allows',['--jsonl','--unquoted=false','@'],b'{}\n',0,b'{}\n',env=env)
for n in [1,2,10485776,67108864]:
    data=b'1'+b' '*(n-1)
    case('limit_N_'+str(n),['--jsonl','--max-record-bytes='+str(n),'@'],data+b'\r\n',0,b'1\n')
    case('limit_Nplus1_'+str(n),['--jsonl','--on-error=skip','--max-record-bytes='+str(n),'@'],data+b' \r\n1',2,b'1\n','line 1: record-too-long')
case('raw_utf8_bytes',['--jsonl','--max-record-bytes=3','@'],'"é"\n'.encode(),2,b'','record-too-long')
case('whitespace_checked_first',['--jsonl','--on-error=skip','--max-record-bytes=2','@'],b'   \n1\n',2,b'1\n','record-too-long')
case('default_exact',['--jsonl','@'],b'1'+b' '*10485775+b'\n',0,b'1\n')
case('default_plus_one',['--jsonl','--on-error=skip','@'],b'1'+b' '*10485776+b'\n2\n',2,b'2\n','record-too-long')
case('serialization_fatal_skip',['--jsonl','--on-error=skip','sum(@)'],b'[1e308,1e308]\n[1]\n',3,b'','marshalling')
case('read_failure_skip',['--jsonl','--on-error=skip','-f','.', '@'],b'',3,b'','reading input')
with open('/dev/full','wb') as full:
    start=now();p=subprocess.run(['./jp','--jsonl','--on-error=skip','@'],cwd=root,input=b'{}\n{}\n',stdout=full,stderr=subprocess.PIPE,timeout=10)
    results.append(dict(label='write_failure_skip',argv=['./jp','--jsonl','--on-error=skip','@'],started_at=start,finished_at=now(),exit_code=p.returncode,stderr=p.stderr.decode(),passed=p.returncode==3))
(root/'input.jsonl').write_bytes(b'{"name":"Ada"}\r\n{"name":"Lin"}')
(root/'expr.txt').write_text('name')
for f in ['-f','--filename']:
    for e in ['-e','--expr-file']:
        case('files_'+f+'_'+e,['--jsonl',f,'input.jsonl',e,'expr.txt'],b'',0,b'"Ada"\n"Lin"\n')
start=now();p=subprocess.Popen(['./jp','--jsonl','name'],cwd=root,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
p.stdin.write(b'{"name":"Ada"}\n');p.stdin.flush()
ready=select.select([p.stdout],[],[],5)[0]
first=p.stdout.readline() if ready else b''
p.stdin.close();p.wait(timeout=10)
results.append(dict(label='output_before_EOF',started_at=start,finished_at=now(),first_result=first.decode(),stdin_open_when_observed=True,exit_code=p.returncode,passed=first==b'"Ada"\n'))

baseline=json.load(open(RUN/'evidences/dev-flow/worktree/baseline.json'))['manifest']
source=json.load(open(RUN/'evidences/dev-flow/implementations/source.json'))['review']['raw_response']['manifest']
bh={x['path']:x['sha256'] for x in baseline};sh={x['path']:x['sha256'] for x in source}
changed=sorted(p for p in set(bh)|set(sh) if bh.get(p)!=sh.get(p))
allowed=['README.md','jp.go','jsonl.go','jp_test.go','test/cases/jsonl.bats']
results.append(dict(label='scope_and_protected_files',changed=changed,passed=changed==sorted(allowed)))
json.dump(dict(snapshot='evidences/delivery-snapshots/jp-jsonl',origin='collector',results=results),open(HERE/'independent-verification.json','w'),ensure_ascii=False,indent=2)
print('TOTAL',len(results),'FAILURES',[r['label'] for r in results if r.get('passed') is False])
