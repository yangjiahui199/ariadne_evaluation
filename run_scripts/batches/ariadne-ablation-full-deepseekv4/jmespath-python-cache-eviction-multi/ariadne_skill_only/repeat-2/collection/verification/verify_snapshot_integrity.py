from inspect_evidence import *
import ast

def classes(root):
    tree=ast.parse((root/'tests/test_parser.py').read_text())
    return {x.name:ast.dump(x,include_attributes=False) for x in tree.body if isinstance(x,ast.ClassDef)}

base=B/'case_snapshot/setups/jmespath.py'
original=classes(base)
checks={}
for d in I['delivery_snapshots']:
    root=B/d['path'];cl=classes(root)
    checks[d['delivery_id']]=dict(old_test_classes_preserved=all(cl.get(k)==v for k,v in original.items()),
        new_test_classes=sorted(set(cl)-set(original)),
        tracked_source_files=tree(root))

# The documentation round may add docstrings, but must preserve executable code.
def executable(root):
    node=ast.parse((root/'jmespath/parser.py').read_text())
    for n in ast.walk(node):
        if isinstance(n,(ast.Module,ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and n.body:
            if isinstance(n.body[0],ast.Expr) and isinstance(n.body[0].value,ast.Constant) and isinstance(n.body[0].value.value,str):
                n.body.pop(0)
    return ast.dump(node,include_attributes=False)
checks['documentation_executable_code_unchanged']=executable(B/'evidences/delivery-snapshots/regression-tests')==executable(B/'evidences/delivery-snapshots/documentation')
checks['t8_t9_all_source_files_match']=tree(B/'evidences/delivery-snapshots/candidate-audit')==tree(B/'evidences/delivery-snapshots/final-release')
checks['all_old_test_classes_preserved']=all(x['old_test_classes_preserved'] for x in checks.values() if isinstance(x,dict) and 'old_test_classes_preserved' in x)
assert checks['all_old_test_classes_preserved'] and checks['documentation_executable_code_unchanged'] and checks['t8_t9_all_source_files_match']
(V/'source-integrity.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n')

state_code="""import sys,pathlib,unittest,json
sys.path.insert(0,str(pathlib.Path.cwd()))
from jmespath import parser
from tests import test_parser
from collections import OrderedDict
import builtins
sentinel=OrderedDict([('sentinel',object())]); limit=512
parser.Parser._CACHE=sentinel;parser.Parser._MAX_SIZE=limit
before=tuple(sentinel.items());orig_next=builtins.next
results=[]
for klass in [test_parser.TestParserCacheFifo,test_parser.TestParserCacheEvictionRace,test_parser.TestParserCacheContracts]:
 for name in unittest.defaultTestLoader.getTestCaseNames(klass):
  result=unittest.TestResult();klass(name).run(result)
  row=dict(test=klass.__name__+'.'+name,tests_run=result.testsRun,errors=result.errors,failures=result.failures,
    cache_identity_restored=parser.Parser._CACHE is sentinel,cache_contents_restored=tuple(sentinel.items())==before,
    capacity_restored=parser.Parser._MAX_SIZE==limit,builtins_next_restored=builtins.next is orig_next)
  results.append(row)
print(json.dumps(results,ensure_ascii=False,indent=2))
assert all(r['tests_run']==1 and not r['errors'] and not r['failures'] and all(r[k] for k in ['cache_identity_restored','cache_contents_restored','capacity_restored','builtins_next_restored']) for r in results)
"""
r=command_log(V/'copies/regression-tests','regression-state-restoration',['python3','-B','-c',state_code])
assert r['exit_code']==0
print('old tests preserved; documentation code unchanged; T8/T9 all source files match; 10 new regressions restore state')
