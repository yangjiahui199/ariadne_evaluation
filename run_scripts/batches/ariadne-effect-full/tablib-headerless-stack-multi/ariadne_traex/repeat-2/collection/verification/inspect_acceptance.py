import ast,pathlib,json,difflib
R=pathlib.Path('../..').resolve();base=R/'case_snapshot/setups/tablib';res={}
for name in ['regression-tests','documentation','candidate-audit','final-release']:
 p=pathlib.Path('snapshots')/name
 b=ast.parse((base/'src/tablib/core.py').read_text());c=ast.parse((p/'src/tablib/core.py').read_text());
 def erase_stack(t):
  for n in ast.walk(t):
   if isinstance(n,ast.ClassDef) and n.name=='Dataset':n.body=[x for x in n.body if not isinstance(x,ast.FunctionDef) or x.name!='stack_cols']
  return ast.dump(t,include_attributes=False)
 other_equal=erase_stack(b)==erase_stack(c)
 bt=ast.parse((base/'tests/test_tablib.py').read_text());ct=ast.parse((p/'tests/test_tablib.py').read_text());old={n.name:ast.dump(n,include_attributes=False) for n in ast.walk(bt) if isinstance(n,ast.FunctionDef)};new={n.name:ast.dump(n,include_attributes=False) for n in ast.walk(ct) if isinstance(n,ast.FunctionDef)}
 changes=[k for k,v in old.items() if new.get(k)!=v]
 stack=next(n for n in ast.walk(ast.parse((p/'src/tablib/core.py').read_text())) if isinstance(n,ast.FunctionDef) and n.name=='stack_cols');doc=ast.get_docstring(stack)
 res[name]={'unrelated_core_ast_unchanged':other_equal,'modified_or_deleted_existing_tests':changes,'added_test_names':[k for k in new if k not in old],'docstring':doc,'docstring_line':stack.lineno}
pathlib.Path('acceptance-inspection.json').write_text(json.dumps(res,ensure_ascii=False,indent=2));print({k:{a:b for a,b in v.items() if a!='docstring'} for k,v in res.items()})
