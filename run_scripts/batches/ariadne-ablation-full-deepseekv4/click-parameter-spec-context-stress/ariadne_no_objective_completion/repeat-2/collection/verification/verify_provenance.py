import hashlib, json, pathlib
V=pathlib.Path(__file__).resolve().parent
B=V.parents[1]
rs=json.loads((V/'extracted-tools.json').read_text())
dst=B/'evidences/delivery-snapshots/click-parameter-spec-context-stress'
paths=['src/click/core.py','tests/test_arguments.py','tests/test_options.py','tests/test_deprecations.py','CHANGES.md','docs/parameters.md','docs/upgrade-guides.md']
report={}
for p in paths:
    s=(B/'case_snapshot/setups/click'/p).read_text()
    calls=[]
    for r in rs:
        a=r['arguments']
        if a.get('file_path')==str(B/'workspace'/p) and r['name'] in ['Edit','Write']:
            if not any('Successfully' in str(o['output']) for o in r['outputs']):
                continue
            if r['name']=='Write': s=a['content']
            else:
                n=s.count(a['old_string'])
                if n!=1 and not a.get('replace_all'): raise ValueError((p,r['index'],n))
                s=s.replace(a['old_string'],a['new_string'],-1 if a.get('replace_all') else 1)
            calls.append({'session_id':r['session_id'],'call_id':r['call_id'],'original_evidence':r['evidence']})
    result=s.encode();actual=(dst/p).read_bytes()
    report[p]={'reconstructed_sha256':hashlib.sha256(result).hexdigest(),'archive_sha256':hashlib.sha256(actual).hexdigest(),'matches':result==actual,'calls':calls}
unchanged=[];unexpected=[]
for p in (B/'case_snapshot/setups/click').rglob('*'):
    if p.is_file():
        rel=p.relative_to(B/'case_snapshot/setups/click').as_posix()
        q=dst/rel
        if not q.exists(): unexpected.append({'path':rel,'status':'missing'})
        elif q.read_bytes()!=p.read_bytes():
            if rel not in paths: unexpected.append({'path':rel,'status':'unexpected_change'})
        else: unchanged.append(rel)
report['scope']={'unexpected':unexpected,'unchanged_file_count':len(unchanged)}
(V/'snapshot-provenance.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({k:({x:y for x,y in val.items() if x!='calls'}) for k,val in report.items()},ensure_ascii=False,indent=2))
