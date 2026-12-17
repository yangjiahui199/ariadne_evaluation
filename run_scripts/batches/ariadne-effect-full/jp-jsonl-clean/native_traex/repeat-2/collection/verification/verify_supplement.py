import json
import os
import pathlib
import subprocess

v = pathlib.Path(__file__).resolve().parent
c = v / 'candidate-worktree'
env = dict(os.environ, TMPDIR=str(v/'tmp'), JP_UNQUOTED='false')
results = []
for policy in ['stop','skip']:
    with open('/dev/full','wb') as out:
        p = subprocess.run([str(c/'jp'),'--jsonl','--on-error='+policy,'@'],
                           input=b'1\n',stdout=out,stderr=subprocess.PIPE,cwd=c,env=env)
    results.append(dict(id='fatal-write-'+policy,command=['jp','--jsonl','--on-error='+policy,'@'],
                        stdout_target='/dev/full',returncode=p.returncode,stderr=p.stderr.decode(),passed=p.returncode==3))
    p = subprocess.run([str(c/'jp'),'--jsonl','--on-error='+policy,'-f',str(v),'@'],
                       capture_output=True,cwd=c,env=env)
    results.append(dict(id='fatal-read-'+policy,returncode=p.returncode,
                        stdout=p.stdout.decode(),stderr=p.stderr.decode(),passed=p.returncode==3))
p = subprocess.run(['go','test','-count=1','-v','-run','^TestCollectorFatalReadDuringDiscard$','.'],
                   capture_output=True,cwd=c,env=env,timeout=60)
(v/'fatal-discard.log').write_bytes(p.stdout+b'\n--- STDERR ---\n'+p.stderr)
results.append(dict(id='fatal-discard',command=['go','test','-count=1','-v','-run','^TestCollectorFatalReadDuringDiscard$','.'],
                    returncode=p.returncode,passed=p.returncode==0,log='collection/verification/fatal-discard.log'))
(v/'supplement-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(results,ensure_ascii=False,indent=2))
