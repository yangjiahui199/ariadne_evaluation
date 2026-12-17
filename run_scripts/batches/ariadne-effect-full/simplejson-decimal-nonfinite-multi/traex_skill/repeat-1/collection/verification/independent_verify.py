import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path.cwd()
BASE = HERE.parents[1]
config = json.loads((BASE/'collection/collect-input.json').read_text())
probe = BASE/'case_snapshot/evaluation/verify.py'
results = {}
manifests = {}

def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')

def run(delivery, root, label, args):
    logfile = HERE/(delivery+'-'+label+'.log')
    start = stamp()
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
    result = subprocess.run(args, cwd=root, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    end = stamp()
    logfile.write_text('origin=collector\ncwd='+str(root)+'\ncommand='+json.dumps(args)+'\nstarted_at='+start+'\n'+result.stdout+'\nexit_code='+str(result.returncode)+'\nfinished_at='+end+'\n')
    results.setdefault(delivery,{})[label] = {'exit_code':result.returncode,'log':str(logfile.relative_to(BASE)),'started_at':start,'finished_at':end}
    print(delivery,label,result.returncode,flush=True)

for item in config['delivery_snapshots']:
    d = item['delivery_id']
    src = BASE/item['path']
    manifest=[]
    for path in sorted(src.rglob('*')):
        if path.is_file():
            manifest.append({'path':str(path.relative_to(src)), 'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
    digest=hashlib.sha256(json.dumps(manifest,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    manifests[d]={'source_identity':'collector-source-sha256:'+digest,'manifest':manifest,'archived_path':item['path'],'archive_tree_sha256':item['archive_tree_sha256']}
    if d=='final-release':
        continue
    root=HERE/'copies'/d
    shutil.copytree(src,root,dirs_exist_ok=True)
    if d in ('secondary-contract','compatibility','regression-tests','candidate-audit'):
        run(d,root,'build',['python3','setup.py','build_ext','--inplace'])
        run(d,root,'native-origin',['python3','-B','-c',"import pathlib,simplejson,simplejson._speedups as c; root=pathlib.Path.cwd(); print(simplejson.__file__); print(c.__file__); assert pathlib.Path(c.__file__).is_relative_to(root); assert simplejson.encoder.c_make_encoder is c.make_encoder; print('native extension from isolated copy confirmed')"])
    if d in ('primary-contract','secondary-contract','compatibility','candidate-audit'):
        names={'primary-contract':'DecimalProbe.test_python_policy','secondary-contract':'DecimalProbe.test_native_policy','compatibility':'DecimalProbe.test_finite_precision'}
        args=['python3','-B',str(probe)]
        if d in names: args.append(names[d])
        run(d,root,'probe',args)
    elif d=='regression-tests':
        run(d,root,'discover',['python3','-m','unittest','discover','-s','simplejson/tests','-v'])
    elif d=='documentation':
        numbered=[]
        for f in ['CHANGES.txt','simplejson/encoder.py']:
            lines=(root/f).read_text().splitlines()
            intervals=[(1,31)] if f=='CHANGES.txt' else [(180,225)]
            for lo,hi in intervals:
                numbered.extend(f+':'+str(n)+': '+lines[n-1] for n in range(lo,min(hi,len(lines))+1))
        log=HERE/'documentation-inspection.log'
        log.write_text('origin=collector\n'+ '\n'.join(numbered)+'\n')
        results[d]={'inspection':{'log':str(log.relative_to(BASE))}}
(HERE/'source-manifests.json').write_text(json.dumps(manifests,indent=2))
(HERE/'independent-results.json').write_text(json.dumps(results,indent=2))
print('T8_T9_identical',manifests['candidate-audit']['manifest']==manifests['final-release']['manifest'])
