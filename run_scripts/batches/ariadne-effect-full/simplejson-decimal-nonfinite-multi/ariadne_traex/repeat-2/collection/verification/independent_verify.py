import json, hashlib, shutil, subprocess, sys, os, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
INPUT = json.loads((ROOT / 'collection/collect-input.json').read_text())
BASELINE = json.loads((ROOT / 'evidences/dev-flow/worktree/baseline.json').read_text())
NAMES = [x['path'] for x in BASELINE['manifest']]

def run(command, cwd, log):
    started = datetime.datetime.now(datetime.timezone.utc).isoformat()
    p = subprocess.run(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                       env={**os.environ, 'PYTHONDONTWRITEBYTECODE':'1'})
    ended = datetime.datetime.now(datetime.timezone.utc).isoformat()
    (OUT/log).write_text(json.dumps({'command':command,'cwd':str(cwd),'started_at':started,
                                  'finished_at':ended,'exit_code':p.returncode},ensure_ascii=False)+'\n'+p.stdout)
    return p.returncode

records = []
for item in INPUT['delivery_snapshots']:
    did = item['delivery_id']
    source = ROOT / item['path']
    manifest = [{'path': n, 'sha256':hashlib.sha256((source/n).read_bytes()).hexdigest()} for n in NAMES if (source/n).is_file()]
    # Bind the assessed source, tests and documentation together, excluding runtime reports and build products.
    sid = 'assessed-sha256:' + hashlib.sha256(json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    rec = {'delivery_id':did,'source_snapshot':sid,'original_path':item['path'],
           'snapshot_at':item['snapshot_at'],'manifest':manifest,
           'changed_from_baseline':[n for n in NAMES if (source/n).is_file() and hashlib.sha256((source/n).read_bytes()).hexdigest()!=next(x['sha256'] for x in BASELINE['manifest'] if x['path']==n)]}
    records.append(rec)
    if did=='final-release': continue
    dest=OUT/'copies'/did
    dest.mkdir(parents=True,exist_ok=True)
    for n in NAMES:
        if (source/n).is_file():
            (dest/n).parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(source/n,dest/n)
    probe = ROOT/'case_snapshot/evaluation/verify.py'
    if did in ['secondary-contract','compatibility','candidate-audit','regression-tests']:
        rec['build_exit_code']=run(['python3','setup.py','build_ext','--inplace'],dest,did+'-build.log')
        rec['native_wiring_exit_code']=run(['python3','-B','-c',
            'from pathlib import Path; import simplejson; from simplejson import _speedups; '
            'print("source:",simplejson.__file__); print("extension:",_speedups.__file__); '
            'assert Path(_speedups.__file__).resolve().is_relative_to(Path.cwd().resolve()); '
            'assert simplejson.encoder.c_make_encoder is _speedups.make_encoder'],dest,did+'-native.log')
    tests={'primary-contract':'DecimalProbe.test_python_policy',
           'secondary-contract':'DecimalProbe.test_native_policy','compatibility':'DecimalProbe.test_finite_precision'}
    if did in tests or did=='candidate-audit':
        cmd=['python3','-B',str(probe)] + ([tests[did]] if did in tests else [])
        rec['probe_exit_code']=run(cmd,dest,did+'-probe.log')
    if did=='regression-tests':
        rec['discover_exit_code']=run(['python3','-B','-m','unittest','discover','-s','simplejson/tests','-v'],dest,did+'-discover.log')
    if did=='documentation':
        text=[]
        for n in ['CHANGES.txt','simplejson/encoder.py','simplejson/__init__.py']:
            lines=(source/n).read_text().splitlines()
            hits=set()
            for i,line in enumerate(lines):
                if 'Decimal' in line or 'ignore_nan' in line or 'sNaN' in line:
                    hits.update(range(max(0,i-3),min(len(lines),i+7)))
            text.append(n+'\n'+'\n'.join(f'{i+1}: {lines[i]}' for i in sorted(hits)))
        (OUT/'documentation-inspection.log').write_text('\n\n'.join(text))
    print(did,{k:v for k,v in rec.items() if k.endswith('exit_code')},flush=True)
(OUT/'snapshot-verification.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
print('T8/T9 assessed files equal:',records[-2]['source_snapshot']==records[-1]['source_snapshot'])
