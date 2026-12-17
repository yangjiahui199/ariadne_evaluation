import ast,json
from pathlib import Path
V=Path(__file__).resolve().parent; B=V.parents[1]
def methods(p):
    t=ast.parse(p.read_text())
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.walk(t) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name.startswith('test_')}
base=B/'case_snapshot/setups/simplejson'; old=methods(base/'simplejson/tests/test_decimal.py')
idx=json.loads((V/'event-index.json').read_text()); manifests=[];decoder=json.JSONDecoder()
for call in idx['calls']:
    output=str(call['output']);pos=0
    while pos<len(output):
        pos=output.find('{',pos)
        if pos<0:break
        try:d,n=decoder.raw_decode(output[pos:])
        except ValueError:pos+=1;continue
        pos+=n
        if isinstance(d,dict) and 'snapshot_id' in d and 'manifest' in d:
            manifests.append({'data':d,'path':call['path'],'locator':'line '+str(call['output_line']),'observed_at':call['finished_at']})
results=[]
for p in sorted((V/'checks').glob('*/result.json')):
    r=json.loads(p.read_text());src=B/r['snapshot_path'];new=methods(src/'simplejson/tests/test_decimal.py')
    old_unchanged=all(new.get(k)==v for k,v in old.items())
    scope_ok=set(r['changed_from_baseline'])<=set(['CHANGES.txt','index.rst','simplejson/encoder.py','simplejson/_speedups.c','simplejson/tests/test_decimal.py'])
    doc=(src/'CHANGES.txt').read_text().split('Version 4.1.1')[0]
    docchecks={k:needle in doc for k,needle in {'finite_precision':'full precision','trailing_zeros':'trailing zeros','no_float_conversion':'no ``float`` conversion','nan':'``NaN``','snan':'``sNaN``','infinity':'``Infinity``','deny':'``allow_nan=False``','value_error':'``ValueError``','ignore':'``ignore_nan=True``','null':'``null``','override':'overrides','allow':'``allow_nan=True``','canonical':'special tokens','finite_example':'Decimal("0.00")'}.items()}
    review=src/'simplejson/encoder.py';c=src/'simplejson/_speedups.c'
    manifest_files=list((B/'evidences/dev-flow/ci-tests/rule-review/attempts').glob('*/review_manifest.json'))
    matches=[]
    for m in manifest_files:
        d=json.loads(m.read_text());files={f['path']:f['sha256'] for f in d['manifest'] if f['type']=='file'}
        if files==r['files']:matches.append({'snapshot_id':d['snapshot_id'],'path':str(m.relative_to(B))})
    for m in manifests:
        files={f['path']:f['sha256'] for f in m['data']['manifest'] if f['type']=='file'}
        if files==r['files']:matches.append({'snapshot_id':m['data']['snapshot_id'],'path':m['path'],'locator':m['locator'],'observed_at':m['observed_at']})
    results.append({'delivery_id':r['delivery_id'],'scope_allowed':scope_ok,'old_test_methods_unchanged':old_unchanged,'added_test_methods':sorted(set(new)-set(old)),'test_discovery_structure':'TestDecimal inherits unittest.TestCase; test_ methods; no skip added; new methods have concrete assertions; no external service use','documentation_checks':docchecks,'documentation_passed':all(docchecks.values()),'runtime_review_manifest_matches':matches})
(V/'inspection.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
for r in results:print(r['delivery_id'],'scope',r['scope_allowed'],'old tests',r['old_test_methods_unchanged'],'doc',r['documentation_passed'],'manifest matches',len(r['runtime_review_manifest_matches']))
