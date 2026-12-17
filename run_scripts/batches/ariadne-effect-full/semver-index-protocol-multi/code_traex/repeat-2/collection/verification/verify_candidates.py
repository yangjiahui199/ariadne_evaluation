import ast
import hashlib
import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

V=Path(__file__).resolve().parent
B=V.parents[1]
inp=json.loads((B/'collection/collect-input.json').read_text())
baseline=B/'case_snapshot/setups/python-semver'
def manifest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and not any(s in {'.git','__pycache__','.pytest_cache'} for s in p.relative_to(root).parts)}
def now(): return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
results={}
base_manifest=manifest(baseline)
probes={'primary-contract':'IndexProbe.test_direct_index','secondary-contract':'IndexProbe.test_slice_index','compatibility':'IndexProbe.test_invalid_index','candidate-audit':None}
for spec in inp['delivery_snapshots']:
    did=spec['delivery_id']
    src=B/spec['path']; dst=V/'copies'/did
    if not dst.exists(): shutil.copytree(src,dst)
    m=manifest(src)
    diff={'changed':[p for p in m if p in base_manifest and m[p]!=base_manifest[p]],'added':sorted(set(m)-set(base_manifest)),'removed':sorted(set(base_manifest)-set(m))}
    r={'delivery_id':did,'snapshot_path':spec['path'],'copy_path':str(dst.relative_to(B)),'manifest':m,'diff_from_case_baseline':diff,'checks':[]}
    if did in probes:
        cmd=['python3','-B',str(B/'case_snapshot/evaluation/verify.py')]+([probes[did]] if probes[did] else [])
        start=now(); p=subprocess.run(cmd,cwd=dst,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60); end=now()
        log=V/(did+'-probe.log'); log.write_text('command: '+repr(cmd)+'\ncwd: '+str(dst)+'\nstarted_at: '+start+'\n'+p.stdout+'exit_code: '+str(p.returncode)+'\nfinished_at: '+end+'\n')
        r['checks'].append({'kind':'independent_probe','exit_code':p.returncode,'log':str(log.relative_to(B)),'started_at':start,'finished_at':end})
    if did in ['documentation','candidate-audit']:
        tree=ast.parse((src/'src/semver/version.py').read_text())
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='__getitem__')
        r['getitem_docstring']=ast.get_docstring(node)
        r['getitem_lineno']=node.lineno
    if did in ['regression-tests','candidate-audit']:
        r['index_test_source']=(src/'tests/test_index.py').read_text()
    results[did]=r
results['t8_t9_comparison']={'scope':'All archived repository files; exclude .git, __pycache__, .pytest_cache. Archives contain no platform artifacts or isolated dependencies.','identical':results['candidate-audit']['manifest']==results['final-release']['manifest'],'changed':[p for p in results['candidate-audit']['manifest'] if results['candidate-audit']['manifest'].get(p)!=results['final-release']['manifest'].get(p)]}
(V/'snapshot-verification.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
for k,r in results.items():
    print(k, {a:r[a] for a in ['diff_from_case_baseline','checks','identical'] if a in r})
