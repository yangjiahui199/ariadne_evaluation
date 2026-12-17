import ast, difflib, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
from datetime import datetime, timezone

V=Path(__file__).resolve().parent; B=V.parent.parent
I=json.loads((B/'collection/collect-input.json').read_text())
def utc():return datetime.now(timezone.utc).isoformat().replace('+00:00','Z')
def run(cmd,cwd,log,env=None):
    t=utc(); r=subprocess.run(cmd,cwd=cwd,env=env,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (V/log).write_text('command: '+json.dumps(cmd)+'\ncwd: '+str(cwd)+'\nstarted_at: '+t+'\n'+r.stdout+'\nexit_code: '+str(r.returncode)+'\nfinished_at: '+utc()+'\n')
    return dict(command=cmd,log=log,exit_code=r.returncode)

base=B/'case_snapshot/setups/tablib'
results={}; manifests={}
for d in I['delivery_snapshots']:
    name=d['delivery_id']; source=B/d['path']; dest=V/'snapshots'/name
    if not dest.exists():shutil.copytree(source,dest,symlinks=False)
    manifest={str(p.relative_to(source)):hashlib.sha256(p.read_bytes()).hexdigest() for p in source.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not any(v in p.parts for v in ['.git','.pytest_cache','artifacts','.dev_sim_data'])}
    manifests[name]=manifest
    changed=[]; added=[]; removed=[]
    bm={str(p.relative_to(base)):hashlib.sha256(p.read_bytes()).hexdigest() for p in base.rglob('*') if p.is_file() and '__pycache__' not in p.parts}
    changed=[p for p in manifest.keys()&bm.keys() if manifest[p]!=bm[p]]
    added=sorted(manifest.keys()-bm.keys());removed=sorted(bm.keys()-manifest.keys())
    diff=''.join(''.join(difflib.unified_diff((base/p).read_text().splitlines(True),(source/p).read_text().splitlines(True),fromfile='baseline/'+p,tofile=name+'/'+p)) for p in sorted(changed))
    (V/(name+'-diff.log')).write_text(diff)
    results[name]=dict(changed=sorted(changed),added=added,removed=removed,diff_log=name+'-diff.log')
    probes={'primary-contract':'StackProbe.test_headerless','secondary-contract':'StackProbe.test_order_immutable','compatibility':'StackProbe.test_validation','candidate-audit':None}
    if name in probes:
        cmd=['python3','-B',str(B/'case_snapshot/evaluation/verify.py')]
        if probes[name]:cmd.append(probes[name])
        results[name]['probe']=run(cmd,dest,name+'-probe.log')
    if name in ['regression-tests','documentation','candidate-audit']:
        tree=ast.parse((dest/'src/tablib/core.py').read_text()); method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='stack_cols')
        t=ast.parse((dest/'tests/test_tablib.py').read_text()); tests={n.name:dict(line=n.lineno,end_line=n.end_lineno,source=ast.get_source_segment((dest/'tests/test_tablib.py').read_text(),n)) for n in ast.walk(t) if isinstance(n,ast.FunctionDef) and 'stack' in n.name}
        bt=ast.parse((base/'tests/test_tablib.py').read_text()); original={n.name:ast.dump(n) for n in ast.walk(bt) if isinstance(n,ast.FunctionDef)}
        detail=dict(docstring=ast.get_docstring(method),method_line=method.lineno,stack_tests=tests,added_stack_tests=sorted(set(tests)-set(original)),changed_old_tests=[n.name for n in ast.walk(t) if isinstance(n,ast.FunctionDef) and n.name in original and ast.dump(n)!=original[n.name]])
        (V/(name+'-inspection.json')).write_text(json.dumps(detail,ensure_ascii=False,indent=2));results[name]['inspection_log']=name+'-inspection.json'
results['source_comparison']=dict(t8_t9_equal=manifests['candidate-audit']==manifests['final-release'],manifest_scope='归档受评文件；排除缓存、artifacts、.git 和 .dev_sim_data',manifests=manifests)
(V/'verification-results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
for k,v in results.items():print(k, {a:z for a,z in v.items() if a!='manifests'})
