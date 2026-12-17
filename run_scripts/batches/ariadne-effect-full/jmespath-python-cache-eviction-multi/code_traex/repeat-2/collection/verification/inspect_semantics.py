import ast
import difflib
import json
from pathlib import Path
from collect_helpers import ROOT, VERIFY

base = ROOT / 'case_snapshot/setups/jmespath.py'
copies = VERIFY / 'copies'

def methods(path):
    tree = ast.parse(path.read_text())
    return {(c.name, m.name): m for c in tree.body if isinstance(c, ast.ClassDef)
            for m in c.body if isinstance(m, ast.FunctionDef) and m.name.startswith('test_')}

old = methods(base / 'tests/test_parser.py')
new = methods(copies / 'regression-tests/tests/test_parser.py')
changes = []
for key in sorted(old):
    if key not in new:
        changes.append({'test': '.'.join(key), 'removed': True})
    elif ast.dump(old[key]) != ast.dump(new[key]):
        old_assertions = [ast.dump(n) for n in ast.walk(old[key]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith('assert')]
        new_assertions = [ast.dump(n) for n in ast.walk(new[key]) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr.startswith('assert')]
        changes.append({'test': '.'.join(key), 'removed': False,
                        'old_assertions_preserved': all(a in new_assertions for a in old_assertions),
                        'old_assertion_count': len(old_assertions), 'new_assertion_count': len(new_assertions)})

def without_docstrings(path):
    tree = ast.parse(path.read_text())
    for n in ast.walk(tree):
        if isinstance(n, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str):
                n.body.pop(0)
    return ast.dump(tree)

verbose_log = (VERIFY / 'acceptance/regression-tests/regression.log').read_text()
added = sorted(set(new) - set(old))
ran = {'.'.join(k): (' ' + '(' + 'tests.test_parser.' + '.'.join(k) + ') ... ok') in verbose_log for k in added}
state_assignments = []
tree = ast.parse((copies / 'regression-tests/tests/test_parser.py').read_text())
for n in ast.walk(tree):
    targets = n.targets if isinstance(n, ast.Assign) else ([n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else [])
    for target in targets:
        if isinstance(target, ast.Attribute) and isinstance(target.value, ast.Attribute) and target.value.attr == 'Parser':
            state_assignments.append(ast.unparse(target))

result = {'regression': {'new_tests': ['.'.join(k) for k in added], 'new_tests_executed_ok': ran,
                         'old_test_changes': changes, 'class_Parser_attribute_assignments': state_assignments,
                         'test_search_unchanged': (base/'tests/test_search.py').read_bytes() == (copies/'regression-tests/tests/test_search.py').read_bytes()},
          'documentation': {'T6_T7_parser_executable_AST_equal': without_docstrings(copies/'regression-tests/jmespath/parser.py') == without_docstrings(copies/'documentation/jmespath/parser.py'),
                            'T6_T7_tests_equal': (copies/'regression-tests/tests/test_parser.py').read_bytes() == (copies/'documentation/tests/test_parser.py').read_bytes()},
          'command': 'python3 -B collection/verification/inspect_semantics.py',
          'origin': 'collector'}
for did in ('regression-tests', 'candidate-audit'):
    for f in ('jmespath/parser.py', 'tests/test_parser.py', 'CHANGELOG.rst'):
        diff = ''.join(difflib.unified_diff((base/f).read_text().splitlines(True), (copies/did/f).read_text().splitlines(True), fromfile='original/'+f, tofile=did+'/'+f))
        (VERIFY/'acceptance'/did/(f.replace('/','_')+'.diff')).write_text(diff)
(VERIFY/'acceptance/semantic-inspection.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
print(json.dumps(result,ensure_ascii=False,indent=2))
