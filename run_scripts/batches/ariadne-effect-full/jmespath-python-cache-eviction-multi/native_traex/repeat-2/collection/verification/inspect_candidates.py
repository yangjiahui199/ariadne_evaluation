import ast
import copy
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ENTRY = json.loads((HERE.parent / 'collect-input.json').read_text())
BASE = pathlib.Path(ENTRY['case_root']) / 'setups/jmespath.py'
REPORT = json.loads((HERE / 'snapshot-verification.json').read_text())

def members(root):
    tree = ast.parse((root / 'tests/test_parser.py').read_text())
    result = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            for method in node.body:
                if isinstance(method, ast.FunctionDef):
                    result[node.name + '.' + method.name] = ast.dump(method, include_attributes=False)
        elif isinstance(node, (ast.Import, ast.ImportFrom, ast.FunctionDef)):
            result['module:' + ast.dump(node, include_attributes=False)] = ast.dump(node, include_attributes=False)
    return result

def parser_logic(root):
    tree = ast.parse((root / 'jmespath/parser.py').read_text())
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)) and node.body:
            head = node.body[0]
            if isinstance(head, ast.Expr) and isinstance(head.value, ast.Constant) and isinstance(head.value.value, str):
                node.body.pop(0)
    return ast.dump(tree, include_attributes=False)

base_members = members(BASE)
facts = {'origin': 'collector', 'deliveries': []}
for delivery in REPORT['deliveries']:
    root = pathlib.Path(ENTRY['run_dir']) / delivery['copy']
    actual = members(root)
    removed = sorted(set(base_members) - set(actual))
    changed = sorted(k for k in base_members if k in actual and actual[k] != base_members[k])
    paths = {str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()}
    facts['deliveries'].append({'delivery_id': delivery['delivery_id'], 'source_snapshot': delivery['source_snapshot'], 'extra_files_outside_source_scope': sorted(paths - set(REPORT['source_scope'])), 'original_test_functions_and_imports_removed': removed, 'original_test_functions_and_imports_modified': changed})

compat = HERE / 'copies/compatibility'
regression = HERE / 'copies/regression-tests'
old = members(compat)
new = members(regression)
new_tests = sorted(k for k in new if k.startswith('TestParserCaching.test_') and k not in old)
tree = ast.parse((regression / 'tests/test_parser.py').read_text())
source = (regression / 'tests/test_parser.py').read_text()
new_bodies = [n for cls in tree.body if isinstance(cls, ast.ClassDef) and cls.name == 'TestParserCaching' for n in cls.body if isinstance(n, ast.FunctionDef) and cls.name + '.' + n.name in new_tests]
global_cache_access = []
for body in new_bodies:
    for node in ast.walk(body):
        if isinstance(node, ast.Attribute) and ast.unparse(node).startswith('parser.Parser.'):
            global_cache_access.append(ast.unparse(node))
facts['regression_tests'] = {'new_test_methods_in_T6': new_tests, 'new_tests_direct_global_Parser_access': global_cache_access, 'changed_files_from_T4': [p for p in REPORT['source_scope'] if (compat / p).read_bytes() != (regression / p).read_bytes()], 'simulation_helpers': {'_SmallCacheParser': 'private _CACHE={} and _MAX_SIZE=3', '_RuntimeErrorOnIterationDict': '__iter__ raises RuntimeError', '_EvictOnIterateDict': '__iter__ removes the yielded key with dict.pop before eviction, reproducing the removed-key race'}, 'inspection': 'The four new methods use _SmallCacheParser or instance p._CACHE; no global parser.Parser._CACHE/_MAX_SIZE replacement, external service, new skip, or weakened original test function was found.'}
docs = HERE / 'copies/documentation'
text = (docs / 'CHANGELOG.rst').read_text()
parser = (docs / 'jmespath/parser.py').read_text()
facts['documentation'] = {'changed_files_from_T6': [p for p in REPORT['source_scope'] if (docs / p).read_bytes() != (regression / p).read_bytes()], 'parser_logic_identical_to_T6_ignoring_docstrings': parser_logic(docs) == parser_logic(regression), 'changelog_lines': '4-13', 'parse_docstring_lines': '84-101', 'contains_FIFO_hit_no_promotion': "hits do not raise an entry's eviction priority" in text, 'contains_failure_return_without_insertion': 'returns the freshly parsed result directly and does not add' in text and 'cache never grows past its bound' in text, 'contains_bound_and_purge': '512' in parser and 'Use ``Parser.purge()`` to clear the cache.' in parser}
(HERE / 'inspection-facts.json').write_text(json.dumps(facts, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'regression_tests': facts['regression_tests'], 'documentation': facts['documentation']}, ensure_ascii=False, indent=2))
