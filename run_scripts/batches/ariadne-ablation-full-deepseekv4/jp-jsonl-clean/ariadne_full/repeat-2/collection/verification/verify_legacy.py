from evidence_lib import *
import shutil, subprocess, os, hashlib

baseline=HERE/'legacy-baseline'
baseline.mkdir(exist_ok=True)
# Reconstruct the original source from the original runtime Read output, then hash-check.
original=next(outputs(RECORDS[37]))[0]
source='\n'.join(line.split('\t',1)[1] for line in original.splitlines())+'\n'
expected=next(x['sha256'] for x in json.load(open(RUN/'evidences/dev-flow/worktree/baseline.json'))['manifest'] if x['path']=='jp.go')
assert hashlib.sha256(source.encode()).hexdigest()==expected
(baseline/'jp.go').write_text(source)
for file in ['go.mod','go.sum']:
    shutil.copy2(HERE/'snapshot'/file,baseline/file)
env=dict(os.environ,GOFLAGS='-buildvcs=false')
p=subprocess.run(['go','build','-o','jp','.'],cwd=baseline,env=env,capture_output=True,timeout=60)
assert p.returncode==0,p.stderr
cases=[(['foo.bar'],b'{"foo":{"bar":"baz"}}'),(['-c','@'],b'[1,2]'),(['-u','@'],b'"abc"'),(['@'],b'{}{}'),(['@'],b''),(['['],b'{}'),(['--compact=bogus','@'],b'{}'),(['--does-not-exist','@'],b'{}')]
results=[]
for flags,data in cases:
    rows=[]
    for path in [baseline,HERE/'snapshot']:
        p=subprocess.run(['./jp']+flags,cwd=path,env=env,input=data,capture_output=True,timeout=10)
        rows.append(dict(exit_code=p.returncode,stdout=p.stdout.decode(),stderr=p.stderr.decode()))
    # Ignore newly documented help flags; all actual query/error behavior is compared directly.
    same=rows[0]==rows[1]
    results.append(dict(argv=flags,input=data.decode(),baseline=rows[0],candidate=rows[1],same=same))
json.dump(dict(source_sha256=expected,source_evidence=refs(RECORDS[37]),results=results),open(HERE/'legacy-comparison.json','w'),ensure_ascii=False,indent=2)
print([(r['argv'],r['same'],r['baseline']['exit_code'],r['candidate']['exit_code']) for r in results])
