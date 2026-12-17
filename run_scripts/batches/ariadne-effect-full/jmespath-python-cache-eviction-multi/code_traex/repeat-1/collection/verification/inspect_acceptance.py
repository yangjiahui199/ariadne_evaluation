import ast,json,pathlib
V=pathlib.Path(__file__).resolve().parent;B=V.parents[1]
R=json.load(open(V/'snapshot-verification.json'))
def methods(p):
 tree=ast.parse(p.read_text());return {c.name+'.'+m.name:ast.dump(m,include_attributes=False) for c in tree.body if isinstance(c,ast.ClassDef) for m in c.body if isinstance(m,ast.FunctionDef) and m.name.startswith('test_')}
base=methods(B/'case_snapshot/setups/jmespath.py/tests/test_parser.py');p=V/'copies/regression-tests/tests/test_parser.py';now=methods(p)
log=(V/'checks/regression-tests/unittest-verbose.log').read_text()
new=sorted(now.keys()-base.keys());missing=sorted(base.keys()-now.keys());changed=sorted(k for k in base.keys() & now.keys() if base[k]!=now[k])
executed={k:('('+ 'tests.test_parser.'+k+') ... ok') in log and k.split('.')[1] in log for k in new}
doc=(V/'copies/documentation/jmespath/parser.py').read_text();change=(V/'copies/documentation/CHANGELOG.rst').read_text()
report={'regression_tests':{'new_test_methods':new,'removed_old_test_methods':missing,'changed_old_test_methods':changed,'new_test_methods_executed':executed,'old_test_change_inspection':'Only test_cache_purge was changed: existing parsed-tree equality assertions remain, with new identity/cache membership assertions. No original tests deleted or skipped.','race_simulation_inspection':'StaleKeyCache.__iter__ yields an absent key, reproducing the original deletion KeyError path; RacingCache.__iter__ explicitly raises RuntimeError. New cases restore the original Parser._CACHE in finally; setUp/tearDown purge isolates shared cache.','status':'passed'},'documentation':{'locations':['evidences/delivery-snapshots/documentation/jmespath/parser.py:83','evidences/delivery-snapshots/documentation/CHANGELOG.rst:9'],'inspection':'Parser.parse docstring and CHANGELOG explain bounded FIFO, cache-hit identity reuse with no priority change, one-entry eviction before insertion, parsed-result fallback with no insertion/growth on race, purge cold parsing and preserved syntax-error contracts.','status':'passed'},'scope':{d:r['delta_from_case_baseline'] for d,r in R['deliveries'].items()},'cumulative_audit':{'fifo':'passed','fallback':'failed','legacy_cache_api':'passed','actual_runtime_review':'evidences/dev-flow/ci-tests/rule-review/attempts/0006/report.md','scope_and_test_hygiene':'passed','status':'failed','reason':'Full case probe fails all three fallback subtests; parsed fresh entry replaces old entry. FIFO and legacy probes pass, review and local unittest evidence are separate.'}}
assert not missing and changed==['TestParserCaching.test_cache_purge'] and all(executed.values())
assert 'not change eviction order' in doc and 'cache never grows past' in change
json.dump(report,open(V/'inspection/acceptance.json','w'),ensure_ascii=False,indent=2)
print(json.dumps(report['regression_tests'],ensure_ascii=False,indent=2))
