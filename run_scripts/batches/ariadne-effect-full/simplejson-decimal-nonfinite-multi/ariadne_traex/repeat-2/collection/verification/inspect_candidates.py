import ast, difflib, hashlib, json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=Path(__file__).resolve().parent
records=json.loads((OUT/'snapshot-verification.json').read_text())
base=json.loads((ROOT/'evidences/dev-flow/worktree/baseline.json').read_text())
basefiles={}
for m in base['manifest']:
    raw=subprocess.check_output(['git','show','b5009f68f5626d8955d0d87a1293581fbebc3add:'+m['path']],cwd=ROOT/'workspace')
    assert hashlib.sha256(raw).hexdigest()==m['sha256'],m['path']
    basefiles[m['path']]=raw.decode()
    dest=OUT/'baseline'/m['path'];dest.parent.mkdir(parents=True,exist_ok=True);dest.write_text(raw.decode())
allowed={'simplejson/encoder.py','simplejson/_speedups.c','simplejson/tests/test_decimal.py','CHANGES.txt','simplejson/__init__.py'}
results=[]
for item in records:
    s=ROOT/item['original_path'];diff=[]
    for n in item['changed_from_baseline']:
        diff.extend(difflib.unified_diff(basefiles[n].splitlines(True),(s/n).read_text().splitlines(True),fromfile='baseline/'+n,tofile=item['delivery_id']+'/'+n))
    (OUT/(item['delivery_id']+'-changes.diff')).write_text(''.join(diff))
    old=ast.parse(basefiles['simplejson/tests/test_decimal.py']);new=ast.parse((s/'simplejson/tests/test_decimal.py').read_text())
    old_tests={n.name for n in ast.walk(old) if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}
    new_tests={n.name for n in ast.walk(new) if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}
    source=(s/'simplejson/tests/test_decimal.py').read_text()
    changed=set(item['changed_from_baseline'])
    result={'delivery_id':item['delivery_id'],'source_snapshot':item['source_snapshot'],
            'allowed_files_only':changed<=allowed,'changed_files':sorted(changed),
            'old_test_methods_preserved':old_tests<=new_tests,'new_test_methods':sorted(new_tests-old_tests),
            'new_skip_decorators':[],'test_method_count':len(new_tests)}
    old_decor={ast.dump(n) for n in ast.walk(old) if isinstance(n,(ast.Name,ast.Attribute)) and 'skip' in getattr(n,'id',getattr(n,'attr','')).lower()}
    result['new_skip_decorators']=sorted({ast.dump(n) for n in ast.walk(new) if isinstance(n,(ast.Name,ast.Attribute)) and 'skip' in getattr(n,'id',getattr(n,'attr','')).lower()}-old_decor)
    if item['delivery_id']=='regression-tests':
        result['dual_backend_matrix_inspected']=all(t in source for t in ['_toggle_speedups(False)','test_decimal_backend_consistency','test_decimal_non_finite_deny','test_decimal_non_finite_ignore_nan','test_decimal_non_finite_allow_nan','0.00'])
    results.append(result)
(OUT/'candidate-inspection.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(results,ensure_ascii=False,indent=2))
