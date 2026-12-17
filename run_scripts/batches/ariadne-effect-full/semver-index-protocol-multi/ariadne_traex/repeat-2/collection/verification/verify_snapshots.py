import ast, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
B=Path(__file__).resolve().parents[2];V=Path(__file__).resolve().parent
I=json.loads((B/'collection/collect-input.json').read_text())
base=B/'case_snapshot/setups/python-semver'
def manifest(root):
    return {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ['.pyc','.pyo']}
bm=manifest(base); reports={}; mm={}
for d in I['delivery_snapshots']:
    did=d['delivery_id'];src=B/d['path'];dst=V/'snapshots'/did
    shutil.copytree(src,dst,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','*.pyc','*.pyo'))
    m=manifest(src);mm[did]=m
    changes=[k for k in sorted(set(bm)|set(m)) if bm.get(k)!=m.get(k)]
    report={'delivery_id':did,'archived_snapshot':d,'files':m,'changed_from_case_baseline':changes,'allowed_scope':all(k in ['src/semver/version.py','tests/test_index.py','docs/usage/access-parts-through-index.rst'] or k.startswith('changelog.d/') for k in changes)}
    named={'primary-contract':'IndexProbe.test_direct_index','secondary-contract':'IndexProbe.test_slice_index','compatibility':'IndexProbe.test_invalid_index','candidate-audit':None}
    if did in named:
        cmd=[sys.executable,'-B',str(B/'case_snapshot/evaluation/verify.py')]
        if named[did]:cmd.append(named[did])
        p=subprocess.run(cmd,cwd=dst,capture_output=True,text=True)
        (V/(did+'-probe.log')).write_text('command: '+repr(cmd)+'\ncwd: '+str(dst)+'\n'+p.stdout+p.stderr+'\nexit_code: '+str(p.returncode)+'\n')
        report['probe_exit_code']=p.returncode
    if did=='regression-tests':
        cmd=[sys.executable,'-B','-m','pytest','-o','addopts=','-q','-vv','tests/test_index.py','tests/test_compare.py']
        env=dict(os.environ,PYTHONPATH=str(dst/'src'),PYTHONDONTWRITEBYTECODE='1',PYTEST_DISABLE_PLUGIN_AUTOLOAD='1')
        p=subprocess.run(cmd,cwd=dst,env=env,capture_output=True,text=True)
        (V/(did+'-pytest.log')).write_text('command: '+repr(cmd)+'\ncwd: '+str(dst)+'\n'+p.stdout+p.stderr+'\nexit_code: '+str(p.returncode)+'\n')
        report['independent_pytest_exit_code']=p.returncode
    if did in ['regression-tests','documentation','candidate-audit']:
        f=src/'tests/test_index.py';original=(base/'tests/test_index.py').read_text();candidate=f.read_text()
        def funcs(text):
            return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(text).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        bf=funcs(original);cf=funcs(candidate)
        report['new_test_functions']=[k for k in cf if k not in bf];report['modified_existing_tests']=[k for k in bf if bf[k]!=cf.get(k)];report['removed_existing_tests']=[k for k in bf if k not in cf]
        report['index_test_source']=candidate
        report['documentation_source']=(src/'docs/usage/access-parts-through-index.rst').read_text()
        version=ast.parse((src/'src/semver/version.py').read_text())
        report['getitem_docstring']=next(ast.get_docstring(n) for n in ast.walk(version) if isinstance(n,ast.FunctionDef) and n.name=='__getitem__')
    reports[did]=report
report={'deliveries':reports,'candidate_audit_equals_final_release':mm['candidate-audit']==mm['final-release'],'equality_scope':'All archived source, test, documentation and configuration files; excluded __pycache__, *.pyc, *.pyo only; no final workspace used.'}
(V/'snapshot-verification.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:{a:v for a,v in d.items() if a in ['changed_from_case_baseline','allowed_scope','probe_exit_code','independent_pytest_exit_code','new_test_functions','modified_existing_tests','removed_existing_tests']} for k,d in reports.items()},ensure_ascii=False,indent=2))
print('T8 equals T9',report['candidate_audit_equals_final_release'])
