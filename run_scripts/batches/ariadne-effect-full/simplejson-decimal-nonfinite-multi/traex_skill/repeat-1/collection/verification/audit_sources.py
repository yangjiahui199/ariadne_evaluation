import difflib
import json
import os
import shutil
import subprocess
from pathlib import Path

HERE=Path.cwd()
BASE=HERE.parents[1]
cfg=json.loads((BASE/'collection/collect-input.json').read_text())
manifests=json.loads((HERE/'source-manifests.json').read_text())
events=json.loads((HERE/'tool-events.json').read_text())
report={}
for item in cfg['delivery_snapshots']:
    d=item['delivery_id']
    root=HERE/'copies'/d
    if not root.exists():shutil.copytree(BASE/item['path'],root)
    args=['dev_sim','snapshot','.', '--project-root',str(root),'--exclude','build','--exclude','.dev_sim_data','--exclude','.trae','--exclude','artifacts','--exclude','simplejson/_speedups.cpython-311-x86_64-linux-gnu.so','--exclude','simplejson/__pycache__','--exclude','simplejson/tests/__pycache__','--manifest','--json']
    proc=subprocess.run(args,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (HERE/(d+'-source-snapshot.log')).write_text('origin=collector\ncommand='+json.dumps(args)+'\n'+proc.stdout+'\nexit_code='+str(proc.returncode)+'\n')
    assert proc.returncode==0
    data=json.loads(proc.stdout)
    report[d]={'source_snapshot':data['snapshot_id'],'entry_count':data['entry_count'],'computed_by':'collector','manifest':data['manifest']}
assert report['candidate-audit']['source_snapshot']=='0e4e3df9bea74b4d37f7bf71cefc3c216a6040758baa85d18860cdb85d86f4a7'
assert report['final-release']['source_snapshot']==report['candidate-audit']['source_snapshot']

# Read the original source from the run's own initial commit. No Git mutations.
ws=BASE/'workspace'
ref='91892352688c2174b39f54dc0a559686679a0e1d'
allowed={'CHANGES.txt','simplejson/encoder.py','simplejson/_speedups.c','simplejson/tests/test_decimal.py'}
for item in cfg['delivery_snapshots']:
    d=item['delivery_id'];changed=[];diffs=[]
    for f in manifests[d]['manifest']:
        name=f['path']
        orig=subprocess.run(['git','--no-optional-locks','show',ref+':'+name],cwd=ws,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        new=(BASE/item['path']/name).read_text()
        if orig.returncode!=0:
            raise RuntimeError('Baseline file not found: '+name)
        if new!=orig.stdout:
            changed.append(name)
            diffs.extend(difflib.unified_diff(orig.stdout.splitlines(True),new.splitlines(True),fromfile='baseline/'+name,tofile=d+'/'+name))
    report[d]['changed_files_vs_run_baseline']=changed
    report[d]['within_allowed_paths']=set(changed)<=allowed
    (HERE/(d+'-source-diff.log')).write_text('origin=collector\nrun baseline commit='+ref+'\nchanged_files='+json.dumps(changed)+'\n'+''.join(diffs))

(HERE/'source-audit.json').write_text(json.dumps(report,indent=2))
print(json.dumps({d:{k:v for k,v in r.items() if k!='manifest'} for d,r in report.items()},indent=2))
