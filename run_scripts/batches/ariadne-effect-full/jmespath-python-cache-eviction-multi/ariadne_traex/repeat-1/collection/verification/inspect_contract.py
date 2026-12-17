import pathlib,ast,json,subprocess,os
V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
def stripped_tree(p):
    tree=ast.parse(p.read_text())
    for node in ast.walk(tree):
        if isinstance(node,(ast.Module,ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)) and node.body and isinstance(node.body[0],ast.Expr) and isinstance(node.body[0].value,ast.Constant) and isinstance(node.body[0].value.value,str):node.body.pop(0)
    return ast.dump(tree,include_attributes=False)
def tests(p):
    tree=ast.parse(p.read_text())
    return {cls.name+'.'+n.name:ast.dump(n,include_attributes=False) for cls in tree.body if isinstance(cls,ast.ClassDef) for n in cls.body if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}
base=tests(B/'case_snapshot/setups/jmespath.py/tests/test_parser.py')
result={}
for d in ['regression-tests','candidate-audit']:
    root=V/'copies'/d;current=tests(root/'tests/test_parser.py')
    old_unchanged=all(current.get(k)==v for k,v in base.items())
    new=sorted(set(current)-set(base))
    code="""import sys,json,unittest
sys.path.insert(0,'.')
from jmespath import parser
import tests.test_parser as mod
rows=[]
for name in json.loads(sys.argv[1]):
 cls,method=name.split('.')
 parser.Parser._CACHE={'sentinel':object()}
 saved=parser.Parser._CACHE; content=dict(saved); size=parser.Parser._MAX_SIZE
 result=unittest.TestResult();getattr(mod,cls)(method).run(result)
 row={'test':name,'errors':len(result.errors),'failures':len(result.failures),'skipped':len(result.skipped),'cache_identity_restored':parser.Parser._CACHE is saved,'cache_content_restored':parser.Parser._CACHE==content,'max_size_restored':parser.Parser._MAX_SIZE==size}
 rows.append(row)
print(json.dumps(rows,indent=2))
assert all(r['errors']==r['failures']==r['skipped']==0 and r['cache_identity_restored'] and r['cache_content_restored'] and r['max_size_restored'] for r in rows)
"""
    p=subprocess.run(['python3','-B','-c',code,json.dumps(new)],cwd=root,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONPATH':str(root)},capture_output=True,text=True)
    log=V/'logs'/d/'regression-isolation.log'
    log.write_text('COLLECTOR COMMAND python3 -B -c <code recorded in collection/verification/inspect_contract.py> '+json.dumps(new)+'\nCWD '+str(root)+'\n'+p.stdout+p.stderr+'\nEXIT_CODE '+str(p.returncode)+'\n')
    result[d]={'original_test_methods_preserved':old_unchanged,'new_test_methods':new,'new_tests_state_isolation_exit_code':p.returncode,'isolation_log':str(log.relative_to(B))}
    assert old_unchanged and p.returncode==0
p6=V/'copies/regression-tests';p7=V/'copies/documentation'
result['documentation']={'parser_executable_ast_unchanged':stripped_tree(p6/'jmespath/parser.py')==stripped_tree(p7/'jmespath/parser.py'),'tests_bytes_unchanged':(p6/'tests/test_parser.py').read_bytes()==(p7/'tests/test_parser.py').read_bytes(),'changelog_required_text_present':all(t in (p7/'CHANGELOG.rst').read_text() for t in ['FIFO cache hit does not','do not write it','cache is not grown']),'parser_compatibility_documented':all(t in (p7/'jmespath/parser.py').read_text() for t in ['Parser.purge()','invalid expressions','search()'])}
assert all(result['documentation'].values())
(V/'contract_inspection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print({k:v for k,v in result['documentation'].items()})
print('Old test AST and new-test state isolation verified for T6 and T8')
